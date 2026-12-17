# Module 17: Business observability

> **Goal:** put business numbers (orders, revenue, conversion, SLA per customer) next to technical data, so you can say "this outage cost $X" and "this release improved conversion".

## 1. Business events (bizevents)
A business event is a record of something meaningful to the business: *order placed*, *payment declined*, *loan approved*, with business fields (amount, product, customer tier). Stored in Grail (`default_bizevents`, 35 days by default), queried with `fetch bizevents`.

| Source | How | Good for |
|---|---|---|
| **OneAgent** | capture rules on request/response payloads of monitored services | data already flowing through your services; no code change |
| **RUM** | captured from the frontend | user-side business actions |
| **Logs / spans** | OpenPipeline **data extraction** turns matching records into bizevents | data already in logs (TrailKart's `order placed`) |
| **Workflows** | a task emits a bizevent | events from automations |
| **API** | `POST /api/v2/bizevents/ingest` | anything else: batch jobs, SaaS webhooks, backends |

### The ingest API
- Content types: `application/json`, `application/cloudevent+json`, `application/cloudevents-batch+json`.
- Limits: 5 MB per request; timestamps up to 24 h in the past and 10 minutes in the future.
- With CloudEvents, `source` becomes `event.provider` and `type` becomes `event.type`.
- Auth: platform token with `openpipeline:bizevents:ingest`, or a classic token with `bizevents.ingest`.

```python
from dtapi import EnvironmentApi
api = EnvironmentApi("https://<env-id>.live.dynatrace.com", "<token>")
api.ingest_bizevent({
    "event.provider": "trailkart.checkout",
    "event.type": "trailkart.order.placed",
    "trailkart.order.id": "o-1001",
    "trailkart.order.total_cents": 18950,
    "trailkart.customer.tier": "gold",
})
```

## 2. Questions you can now answer
The first query works on the `order placed` events TrailKart already logs (once you extract them, hands-on step 1). The other two also need `trailkart.cart.created` and `trailkart.order.declined` events with a `trailkart.customer.tier` field, which you send yourself in step 5.

Revenue per hour, and the dip during the incident:
```dql
fetch bizevents, from: -24h
| filter event.type == "trailkart.order.placed"
| makeTimeseries revenue_cents = sum(trailkart.order.total_cents), interval: 1h
```
Conversion funnel: carts started vs orders placed:
```dql
fetch bizevents, from: -24h
| filter in(event.type, { "trailkart.cart.created", "trailkart.order.placed" })
| summarize events = count(), by: { event.type }
```
Declines by customer tier (is the payment issue hurting gold customers?):
```dql
fetch bizevents, from: -7d
| filter event.type == "trailkart.order.declined"
| summarize declines = count(), by: { trailkart.customer.tier }
| sort declines desc
```

## 3. Joining business and technical data
The trick is a shared key. Put the order ID (or trace ID) on both the bizevent and the spans/logs. Then "which orders failed during problem P-123?" is a join, and every business number links to the traces behind it. TrailKart already puts `trailkart.order.id` on its checkout and payments logs and on the payments `authorize card` span.

## Hands-on
1. In OpenPipeline (Module 08), add a **business event** extraction for TrailKart logs where `event.type == "trailkart.order.placed"`, keeping `trailkart.order.id`, `trailkart.order.total_cents`, `trailkart.order.item_count`.
2. Run `loadgen.py` for 15 minutes. Chart revenue per minute.
3. Turn on payments failures (`failure_rate: 0.3`) for 10 minutes. Estimate the revenue lost: compare with the same window before the chaos.
4. Build a custom alert (Module 11) on orders per 5 minutes dropping below normal.
5. Send `trailkart.cart.created` and `trailkart.order.declined` events with `ingest_bizevent()` (give each a `trailkart.customer.tier` of `gold`, `silver` or `bronze`), then run the funnel and declines queries.

## Pro tips & traps
- **Agree definitions with the business** ("what's an order? before or after payment?") before you build charts they'll quote.
- Don't put personal data (names, emails, card numbers) in bizevents. Mask at ingest if it can arrive (Module 08).
- Money as integer minor units (cents) avoids float rounding.
- A business alert ("orders dropped 40%") catches failures technical alerts miss: a broken button, a bad price, a failing partner.

## Check yourself
<details><summary>1. You send CloudEvents with `type: "order.placed"`. Which field do you filter on in DQL?</summary>`event.type == "order.placed"` (and `source` arrives as `event.provider`).</details>
<details><summary>2. Your orders already appear in application logs. Fastest way to bizevents without code changes?</summary>An OpenPipeline data extraction (business event processor) on those log records.</details>
<details><summary>3. How do you link a revenue dip to the technical cause?</summary>A shared key (order ID / trace ID) across bizevents and spans/logs, plus the problem's timeframe and affected services.</details>

## Sources
- Business events: https://docs.dynatrace.com/latest/observe/business-events.md
- Bizevents ingest API: https://docs.dynatrace.com/latest/reference/api-environment-v2/business-events/bizevents-ingest-post.md
- OpenPipeline data extraction: https://docs.dynatrace.com/latest/ingest/openpipeline/stages-and-processors.md
