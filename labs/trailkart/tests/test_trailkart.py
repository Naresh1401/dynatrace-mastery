"""What these tests prove is exactly what you will rely on in Dynatrace:
one distributed trace per request, correct error semantics, logs linked to
traces, and metrics in the temporality Dynatrace accepts.
"""

from __future__ import annotations

import asyncio

from opentelemetry.sdk.metrics.export import AggregationTemporality
from opentelemetry.trace import SpanKind, StatusCode

from conftest import GOOD_ORDER


def run(coro):
    return asyncio.run(coro)


def test_happy_path_is_one_trace_across_three_services(stack):
    resp = run(stack.client.post("/checkout", json=GOOD_ORDER))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "placed"
    assert body["total_cents"] == 24900 + 2 * 4900

    spans = stack.spans.get_finished_spans()
    services = {s.resource.attributes["service.name"] for s in spans}
    assert services == {"storefront", "checkout", "payments"}
    assert len({s.context.trace_id for s in spans}) == 1, "W3C trace context must propagate end to end"

    roots = [s for s in spans if s.parent is None]
    assert len(roots) == 1
    assert roots[0].resource.attributes["service.name"] == "storefront"
    assert roots[0].kind is SpanKind.SERVER
    assert roots[0].attributes["trailkart.customer.id"] == "cust-042"

    # every span except the root has its parent inside the same trace
    ids = {s.context.span_id for s in spans}
    assert all(s.parent.span_id in ids for s in spans if s.parent is not None)


def test_server_spans_carry_http_semantic_conventions(stack):
    run(stack.client.post("/checkout", json=GOOD_ORDER))
    charge = stack.finished("POST /charge", service="payments")
    assert len(charge) == 1
    attrs = charge[0].attributes
    assert attrs["http.request.method"] == "POST"
    assert attrs["http.route"] == "/charge"
    assert attrs["http.response.status_code"] == 200


def test_database_calls_are_client_spans_with_db_attributes(stack):
    run(stack.client.post("/checkout", json=GOOD_ORDER))
    db_spans = [s for s in stack.finished(service="checkout") if "db.system.name" in s.attributes]
    assert [s.name for s in db_spans] == ["SELECT products", "UPDATE products"]
    assert all(s.kind is SpanKind.CLIENT for s in db_spans)
    assert db_spans[0].attributes["db.query.text"].startswith("SELECT sku, name")


def test_declined_card_is_a_business_outcome_not_a_server_error(stack):
    order = {**GOOD_ORDER, "card_last4": "0000"}
    resp = run(stack.client.post("/checkout", json=order))
    assert resp.status_code == 402

    charge = stack.finished("POST /charge", service="payments")[0]
    assert charge.attributes["http.response.status_code"] == 402
    # 4xx on a SERVER span leaves status UNSET (the caller's fault, not ours)
    assert charge.status.status_code is StatusCode.UNSET
    gateway = stack.finished("authorize card")[0]
    assert gateway.attributes["trailkart.payment.outcome"] == "declined"


def test_gateway_failure_marks_the_right_spans_as_errors(stack):
    stack.payments_chaos.settings.failure_rate = 1.0
    resp = run(stack.client.post("/checkout", json=GOOD_ORDER))
    assert resp.status_code == 502

    gateway = stack.finished("authorize card")[0]
    assert gateway.status.status_code is StatusCode.ERROR
    assert any(e.name == "exception" for e in gateway.events), "exception must be recorded on the span"
    assert gateway.events[0].attributes["exception.type"].endswith("GatewayError")

    # 5xx on SERVER spans = failed request, in every service along the path
    for service, route in [("payments", "POST /charge"), ("checkout", "POST /orders"), ("storefront", "POST /checkout")]:
        span = stack.finished(route, service=service)[0]
        assert span.attributes["http.response.status_code"] >= 500
        assert span.status.status_code is StatusCode.ERROR, f"{service} server span should be an error"


def test_injected_latency_lands_on_the_gateway_span(stack):
    stack.payments_chaos.settings.latency_ms = 300
    run(stack.client.post("/checkout", json=GOOD_ORDER))
    gateway = stack.finished("authorize card")[0]
    duration_s = (gateway.end_time - gateway.start_time) / 1e9
    assert duration_s >= 0.3
    root = [s for s in stack.spans.get_finished_spans() if s.parent is None][0]
    assert (root.end_time - root.start_time) >= (gateway.end_time - gateway.start_time)


def test_n_plus_one_mode_issues_one_query_per_cart_item(stack):
    stack.checkout_chaos.settings.n_plus_one = True
    order = {**GOOD_ORDER, "items": [{"sku": s, "qty": 1} for s in ("TK-TENT-2P", "TK-BAG-0C", "TK-PACK-40", "TK-BOOT-42")]}
    assert run(stack.client.post("/checkout", json=order)).status_code == 200
    selects = [s for s in stack.finished("SELECT products", service="checkout")]
    assert len(selects) == 4


def test_out_of_stock_and_unknown_sku(stack):
    lantern = {**GOOD_ORDER, "items": [{"sku": "TK-LANTERN-01", "qty": 1}]}
    assert run(stack.client.post("/checkout", json=lantern)).status_code == 409
    bogus = {**GOOD_ORDER, "items": [{"sku": "NOPE", "qty": 1}]}
    assert run(stack.client.post("/checkout", json=bogus)).status_code == 404


def test_invalid_input_is_rejected_before_any_downstream_call(stack):
    resp = run(stack.client.post("/checkout", json={**GOOD_ORDER, "card_last4": "12ab"}))
    assert resp.status_code == 422
    assert stack.finished(service="payments") == []


def test_logs_carry_the_trace_and_span_of_the_request(stack):
    run(stack.client.post("/checkout", json=GOOD_ORDER))
    records = [r.log_record for r in stack.logs.get_finished_logs()]
    placed = [r for r in records if r.body == "order placed"]
    assert len(placed) == 1
    rec = placed[0]
    trace_id = stack.spans.get_finished_spans()[0].context.trace_id
    assert rec.trace_id == trace_id, "log must be stamped with the active trace"
    assert rec.span_id != 0
    assert rec.attributes["event.type"] == "trailkart.order.placed"
    assert rec.severity_text == "INFO"


def test_metrics_are_exported_as_delta(stack):
    def orders_placed() -> tuple[int, AggregationTemporality]:
        data = stack.metrics["checkout"].get_metrics_data()
        for rm in data.resource_metrics:
            for sm in rm.scope_metrics:
                for m in sm.metrics:
                    if m.name == "trailkart.orders":
                        pts = [p for p in m.data.data_points if p.attributes.get("order.outcome") == "placed"]
                        return sum(p.value for p in pts), m.data.aggregation_temporality
        return 0, None

    run(stack.client.post("/checkout", json=GOOD_ORDER))
    run(stack.client.post("/checkout", json=GOOD_ORDER))
    value, temporality = orders_placed()
    assert (value, temporality) == (2, AggregationTemporality.DELTA)

    run(stack.client.post("/checkout", json=GOOD_ORDER))
    value, _ = orders_placed()
    assert value == 1, "delta = only what happened since the last collection"


def test_chaos_endpoint_validates_input(stack):
    async def go():
        bad = await stack.payments_client.put("/chaos", json={"failure_rate": 1.5})
        good = await stack.payments_client.put("/chaos", json={"latency_ms": 10, "failure_rate": 0.5})
        return bad, good

    bad, good = run(go())
    assert bad.status_code == 422
    assert good.json() == {"latency_ms": 10, "failure_rate": 0.5, "n_plus_one": False}
