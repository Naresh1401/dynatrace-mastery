"""checkout: validates a cart against inventory, charges the card, records the order.

Owns a small SQLite inventory database. Every query is wrapped in a CLIENT span
with OpenTelemetry database attributes (db.system.name, db.namespace,
db.operation.name, db.query.text), so database calls appear in traces just like
an auto-instrumented driver would show them.

Chaos `n_plus_one=true` switches inventory lookup from one query per order to
one query per cart item: the classic N+1 pattern that Dynatrace makes obvious
in a trace view.
"""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import asynccontextmanager, contextmanager

import httpx
from fastapi import FastAPI, HTTPException
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.trace import SpanKind, Status, StatusCode
from pydantic import BaseModel, Field

from .chaos import Chaos, ChaosSettings
from .telemetry import Telemetry

CATALOG = [
    # sku, name, price_cents, stock
    ("TK-TENT-2P", "Ridge 2-person tent", 24900, 10_000),
    ("TK-BAG-0C", "Summit 0C sleeping bag", 15900, 10_000),
    ("TK-STOVE-01", "Pocket camp stove", 4900, 10_000),
    ("TK-BOOT-42", "Switchback hiking boots (EU 42)", 18900, 10_000),
    ("TK-PACK-40", "Daybreak 40L backpack", 12900, 10_000),
    ("TK-LANTERN-01", "Glowworm LED lantern", 2900, 0),  # always out of stock, on purpose
]


class OrderItem(BaseModel):
    sku: str
    qty: int = Field(gt=0, le=10)


class OrderRequest(BaseModel):
    customer_id: str = Field(min_length=1)
    items: list[OrderItem] = Field(min_length=1, max_length=20)
    card_last4: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")


class OrderResponse(BaseModel):
    order_id: str
    status: str
    total_cents: int
    authorization_code: str | None = None


def _create_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE products (sku TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, stock INTEGER)")
    db.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", CATALOG)
    db.commit()
    return db


def create_app(
    telemetry: Telemetry,
    payments_client: httpx.AsyncClient | None = None,
    payments_url: str = "http://localhost:8003",
    chaos: Chaos | None = None,
) -> FastAPI:
    chaos = chaos or Chaos()
    tracer, log = telemetry.tracer, telemetry.log
    db = _create_db()
    owns_client = payments_client is None
    client = payments_client or httpx.AsyncClient(base_url=payments_url, timeout=10.0)
    HTTPXClientInstrumentor.instrument_client(
        client, tracer_provider=telemetry.tracer_provider, meter_provider=telemetry.meter_provider
    )

    orders = telemetry.meter.create_counter(
        "trailkart.orders", unit="{order}", description="Orders by outcome"
    )
    order_value = telemetry.meter.create_histogram(
        "trailkart.order.value", unit="USD", description="Value of placed orders"
    )

    @contextmanager
    def db_span(operation: str, query: str):
        with tracer.start_as_current_span(f"{operation} products", kind=SpanKind.CLIENT) as span:
            span.set_attribute("db.system.name", "sqlite")
            span.set_attribute("db.namespace", "trailkart")
            span.set_attribute("db.collection.name", "products")
            span.set_attribute("db.operation.name", operation)
            span.set_attribute("db.query.text", query)
            yield span

    async def load_products(skus: list[str]) -> dict[str, tuple]:
        if chaos.settings.n_plus_one:
            rows = {}
            for sku in skus:  # one round trip per item: the N+1 anti-pattern
                q = "SELECT sku, name, price_cents, stock FROM products WHERE sku = ?"
                with db_span("SELECT", q):
                    await chaos.delay()
                    row = db.execute(q, (sku,)).fetchone()
                if row:
                    rows[row[0]] = row
            return rows
        placeholders = ",".join("?" for _ in skus)
        q = f"SELECT sku, name, price_cents, stock FROM products WHERE sku IN ({placeholders})"
        with db_span("SELECT", q):
            await chaos.delay()
            return {row[0]: row for row in db.execute(q, skus).fetchall()}

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        if owns_client:
            await client.aclose()

    app = FastAPI(title="TrailKart checkout", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "service": "checkout"}

    @app.get("/chaos")
    async def get_chaos() -> ChaosSettings:
        return chaos.settings

    @app.put("/chaos")
    async def put_chaos(settings: ChaosSettings) -> ChaosSettings:
        log.warning("chaos settings changed", extra={"otel_attributes": settings.model_dump()})
        return chaos.update(settings)

    @app.get("/products")
    async def products() -> list[dict]:
        q = "SELECT sku, name, price_cents, stock FROM products ORDER BY sku"
        with db_span("SELECT", q):
            rows = db.execute(q).fetchall()
        return [{"sku": s, "name": n, "price_cents": p, "in_stock": st > 0} for s, n, p, st in rows]

    @app.post("/orders")
    async def place_order(req: OrderRequest) -> OrderResponse:
        order_id = uuid.uuid4().hex[:12]
        attrs = {"trailkart.order.id": order_id, "trailkart.customer.id": req.customer_id}

        found = await load_products([i.sku for i in req.items])
        missing = [i.sku for i in req.items if i.sku not in found]
        if missing:
            orders.add(1, {"order.outcome": "unknown_sku"})
            raise HTTPException(status_code=404, detail=f"unknown sku: {', '.join(missing)}")
        short = [i.sku for i in req.items if found[i.sku][3] < i.qty]
        if short:
            orders.add(1, {"order.outcome": "out_of_stock"})
            log.warning("out of stock", extra={"otel_attributes": {**attrs, "trailkart.skus": ",".join(short)}})
            raise HTTPException(status_code=409, detail=f"out of stock: {', '.join(short)}")

        total = sum(found[i.sku][2] * i.qty for i in req.items)
        try:
            resp = await client.post(
                "/charge",
                json={"order_id": order_id, "amount_cents": total, "card_last4": req.card_last4},
            )
        except httpx.HTTPError as exc:
            orders.add(1, {"order.outcome": "payment_unreachable"})
            log.error("payments unreachable", extra={"otel_attributes": attrs})
            raise HTTPException(status_code=502, detail="payments unreachable") from exc

        if resp.status_code == 402:
            orders.add(1, {"order.outcome": "declined"})
            return OrderResponse(order_id=order_id, status="declined", total_cents=total)
        if resp.status_code >= 500:
            orders.add(1, {"order.outcome": "payment_failed"})
            log.error("payment failed", extra={"otel_attributes": {**attrs, "http.response.status_code": resp.status_code}})
            raise HTTPException(status_code=502, detail="payment failed")

        q = "UPDATE products SET stock = stock - ? WHERE sku = ?"
        with db_span("UPDATE", q) as span:
            try:
                db.executemany(q, [(i.qty, i.sku) for i in req.items])
                db.commit()
            except sqlite3.Error as exc:  # pragma: no cover - defensive
                span.record_exception(exc)
                span.set_status(Status(StatusCode.ERROR, str(exc)))
                raise

        orders.add(1, {"order.outcome": "placed"})
        order_value.record(total / 100, {"order.outcome": "placed"})
        # Shaped like a business event (Module 17): one record per order, with
        # an event.type, that OpenPipeline can turn into a bizevent.
        log.info(
            "order placed",
            extra={
                "otel_attributes": {
                    **attrs,
                    "event.type": "trailkart.order.placed",
                    "trailkart.order.total_cents": total,
                    "trailkart.order.item_count": sum(i.qty for i in req.items),
                }
            },
        )
        return OrderResponse(
            order_id=order_id,
            status="placed",
            total_cents=total,
            authorization_code=resp.json()["authorization_code"],
        )

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=telemetry.tracer_provider,
        meter_provider=telemetry.meter_provider,
        excluded_urls="health",
        exclude_spans=["receive", "send"],  # drop per-ASGI-message spans: less noise per trace
    )
    return app
