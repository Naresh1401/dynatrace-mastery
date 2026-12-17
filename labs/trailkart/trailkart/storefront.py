"""storefront: the public API that shoppers (and the load generator) call.

It forwards to checkout and translates checkout's answers into shopper-facing
responses. Its SERVER span is the root of every trace, so this is where
Dynatrace measures what the user actually experienced.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from .checkout import OrderRequest
from .telemetry import Telemetry


def create_app(
    telemetry: Telemetry,
    checkout_client: httpx.AsyncClient | None = None,
    checkout_url: str = "http://localhost:8002",
) -> FastAPI:
    log = telemetry.log
    owns_client = checkout_client is None
    client = checkout_client or httpx.AsyncClient(base_url=checkout_url, timeout=15.0)
    HTTPXClientInstrumentor.instrument_client(
        client, tracer_provider=telemetry.tracer_provider, meter_provider=telemetry.meter_provider
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        if owns_client:
            await client.aclose()

    app = FastAPI(title="TrailKart storefront", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "service": "storefront"}

    @app.get("/products")
    async def products() -> list[dict]:
        resp = await client.get("/products")
        resp.raise_for_status()
        return resp.json()

    @app.post("/checkout")
    async def checkout(order: OrderRequest) -> dict:
        # Attach the customer to the root span so you can filter traces by it.
        trace.get_current_span().set_attribute("trailkart.customer.id", order.customer_id)
        try:
            resp = await client.post("/orders", json=order.model_dump())
        except httpx.HTTPError as exc:
            log.error("checkout unreachable")
            raise HTTPException(status_code=503, detail="checkout unavailable, try again") from exc

        if resp.status_code in (404, 409):
            raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail"))
        if resp.status_code >= 500:
            log.error("checkout failed", extra={"otel_attributes": {"http.response.status_code": resp.status_code}})
            raise HTTPException(status_code=502, detail="we could not complete your order")
        body = resp.json()
        if body["status"] == "declined":
            raise HTTPException(status_code=402, detail="your card was declined")
        return body

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=telemetry.tracer_provider,
        meter_provider=telemetry.meter_provider,
        excluded_urls="health",
        exclude_spans=["receive", "send"],  # drop per-ASGI-message spans: less noise per trace
    )
    return app
