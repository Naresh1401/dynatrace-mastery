"""payments: authorises a card charge through a (fake) external payment gateway.

Things to look for in Dynatrace once this is running:

* the CLIENT span "authorize card" models a call to a third-party gateway;
  chaos latency lands here, so it becomes the slowest span in the trace
* a gateway failure records an exception and sets span status ERROR -> it
  counts as a failed request (HTTP 502)
* a declined card (test card ending 0000) is a *business* outcome: HTTP 402,
  but the server span is NOT marked as an error, because 4xx on a server span
  is the caller's problem under OpenTelemetry semantic conventions. Same for
  Dynatrace failure detection by default. (Module 07 discusses when to change that.)
"""

from __future__ import annotations

import hashlib
import time

from fastapi import FastAPI, HTTPException
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.trace import SpanKind, Status, StatusCode
from pydantic import BaseModel, Field

from .chaos import Chaos, ChaosSettings
from .telemetry import Telemetry

DECLINE_TEST_CARD = "0000"


class GatewayError(RuntimeError):
    """The upstream payment gateway timed out or returned garbage."""


class ChargeRequest(BaseModel):
    order_id: str = Field(min_length=1)
    amount_cents: int = Field(gt=0)
    card_last4: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")


class ChargeResponse(BaseModel):
    order_id: str
    status: str
    authorization_code: str


def create_app(telemetry: Telemetry, chaos: Chaos | None = None) -> FastAPI:
    app = FastAPI(title="TrailKart payments")
    chaos = chaos or Chaos()
    tracer, log = telemetry.tracer, telemetry.log

    charges = telemetry.meter.create_counter(
        "trailkart.payments.charges", unit="{charge}", description="Charge attempts by outcome"
    )
    gateway_ms = telemetry.meter.create_histogram(
        "trailkart.payments.gateway.duration", unit="ms", description="Time spent waiting for the gateway"
    )

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "service": "payments"}

    @app.get("/chaos")
    async def get_chaos() -> ChaosSettings:
        return chaos.settings

    @app.put("/chaos")
    async def put_chaos(settings: ChaosSettings) -> ChaosSettings:
        log.warning("chaos settings changed", extra={"otel_attributes": settings.model_dump()})
        return chaos.update(settings)

    @app.post("/charge")
    async def charge(req: ChargeRequest) -> ChargeResponse:
        started = time.perf_counter()
        with tracer.start_as_current_span("authorize card", kind=SpanKind.CLIENT) as span:
            span.set_attribute("server.address", "gateway.psp.example")
            span.set_attribute("trailkart.order.id", req.order_id)
            span.set_attribute("trailkart.payment.amount_cents", req.amount_cents)

            await chaos.delay()
            if chaos.should_fail():
                err = GatewayError("payment gateway timed out")
                span.record_exception(err)
                span.set_status(Status(StatusCode.ERROR, str(err)))
                charges.add(1, {"payment.outcome": "gateway_error"})
                gateway_ms.record((time.perf_counter() - started) * 1000, {"payment.outcome": "gateway_error"})
                log.error(
                    "payment gateway failed",
                    extra={"otel_attributes": {"trailkart.order.id": req.order_id}},
                )
                raise HTTPException(status_code=502, detail="payment gateway unavailable")

            if req.card_last4 == DECLINE_TEST_CARD:
                span.set_attribute("trailkart.payment.outcome", "declined")
                charges.add(1, {"payment.outcome": "declined"})
                gateway_ms.record((time.perf_counter() - started) * 1000, {"payment.outcome": "declined"})
                log.warning(
                    "card declined",
                    extra={"otel_attributes": {"trailkart.order.id": req.order_id}},
                )
                raise HTTPException(status_code=402, detail="card declined")

            span.set_attribute("trailkart.payment.outcome", "approved")

        charges.add(1, {"payment.outcome": "approved"})
        gateway_ms.record((time.perf_counter() - started) * 1000, {"payment.outcome": "approved"})
        auth = hashlib.sha256(req.order_id.encode()).hexdigest()[:8].upper()
        log.info("payment approved", extra={"otel_attributes": {"trailkart.order.id": req.order_id}})
        return ChargeResponse(order_id=req.order_id, status="approved", authorization_code=auth)

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=telemetry.tracer_provider,
        meter_provider=telemetry.meter_provider,
        excluded_urls="health",
        exclude_spans=["receive", "send"],  # drop per-ASGI-message spans: less noise per trace
    )
    return app
