"""Runs all three TrailKart services in one process, wired together with
in-memory ASGI transports, and captures every span, metric and log record they
emit. No network, no Docker, no Dynatrace tenant needed.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
from opentelemetry.sdk.logs.export import InMemoryLogRecordExporter
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from trailkart import checkout, payments, storefront  # noqa: E402
from trailkart.chaos import Chaos  # noqa: E402
from trailkart.telemetry import DELTA_TEMPORALITY, build_telemetry  # noqa: E402


@dataclass
class Stack:
    client: httpx.AsyncClient  # talks to storefront, like a shopper would
    spans: InMemorySpanExporter
    logs: InMemoryLogRecordExporter
    metrics: dict[str, InMemoryMetricReader]
    payments_chaos: Chaos
    checkout_chaos: Chaos
    payments_client: httpx.AsyncClient
    checkout_client: httpx.AsyncClient

    def finished(self, name: str | None = None, service: str | None = None):
        out = []
        for s in self.spans.get_finished_spans():
            if name and s.name != name:
                continue
            if service and s.resource.attributes.get("service.name") != service:
                continue
            out.append(s)
        return out


@pytest.fixture
def stack() -> Stack:
    spans = InMemorySpanExporter()
    logs = InMemoryLogRecordExporter()
    readers = {
        name: InMemoryMetricReader(preferred_temporality=DELTA_TEMPORALITY)
        for name in ("storefront", "checkout", "payments")
    }

    def tel(name: str):
        return build_telemetry(name, span_exporter=spans, metric_reader=readers[name], log_exporter=logs)

    pay_chaos, chk_chaos = Chaos(seed=1), Chaos(seed=2)
    pay_app = payments.create_app(tel("payments"), chaos=pay_chaos)
    pay_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=pay_app), base_url="http://payments")
    chk_app = checkout.create_app(tel("checkout"), payments_client=pay_client, chaos=chk_chaos)
    chk_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=chk_app), base_url="http://checkout")
    sf_app = storefront.create_app(tel("storefront"), checkout_client=chk_client)
    shopper = httpx.AsyncClient(transport=httpx.ASGITransport(app=sf_app), base_url="http://storefront")
    return Stack(shopper, spans, logs, readers, pay_chaos, chk_chaos, pay_client, chk_client)


GOOD_ORDER = {
    "customer_id": "cust-042",
    "items": [{"sku": "TK-TENT-2P", "qty": 1}, {"sku": "TK-STOVE-01", "qty": 2}],
    "card_last4": "4242",
}
