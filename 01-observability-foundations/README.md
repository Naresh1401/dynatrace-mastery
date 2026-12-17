# Module 01: Observability foundations

> **Goal:** understand the signals, the questions they answer and the vocabulary, *before* touching Dynatrace. Tools change; these ideas don't.

## Why it matters
Every Dynatrace feature is one of these ideas, productised. If you know *why* a trace has spans or *why* metrics need temporality, Dynatrace's screens stop being magic and start being obvious.

## 1. Monitoring vs observability
- **Monitoring** answers questions you knew to ask in advance ("is CPU > 90%?").
- **Observability** lets you answer questions you did *not* anticipate ("why are only Android users in Germany failing checkout since 14:02?") from the data the system already emits.

You need both. Dynatrace does monitoring automatically (baselines, problems) and gives you observability through Grail + DQL.

## 2. The signals

| Signal | What it is | Answers | In Dynatrace (Grail) |
|---|---|---|---|
| **Metrics** | numbers over time, aggregated | *is* something wrong? how much? trend? | `timeseries` command, metrics bucket |
| **Logs** | timestamped text or structured records | *what* happened, in the app's own words | `fetch logs` |
| **Traces / spans** | one request's journey across services; each step is a span | *where* is time spent or the error raised? | `fetch spans`, Distributed Tracing app |
| **Events** | discrete changes: deployments, config changes, alerts | *what changed* just before it broke? | `fetch events`, `dt.davis.events` |
| **User sessions** | real users' page loads, clicks, errors | *who* is affected and how badly? | `fetch user.events`, `user.sessions` |
| **Business events** | orders, payments, sign-ups with business fields | *how much money* is it costing? | `fetch bizevents` |
| **Topology** | what runs where, what calls what | *what else* is affected, what's the root cause? | Smartscape |

Pro habit: an incident investigation moves **metric → trace → log → topology → event** ("something is slow" → "this span is slow" → "this error message" → "it runs on this node, which…" → "…was redeployed 3 minutes earlier").

## 3. Methods for choosing what to measure
- **Four Golden Signals** (Google SRE): latency, traffic, errors, saturation.
- **RED** (for request-driven services): **R**ate, **E**rrors, **D**uration. Dynatrace's service view is RED.
- **USE** (for resources): **U**tilisation, **S**aturation, **E**rrors. Dynatrace's host/process views are USE.

## 4. Distributed tracing in 5 minutes
- A **trace** = one request end to end. It has a **trace ID** (16 bytes).
- A **span** = one unit of work (an HTTP call, a DB query). It has a **span ID** (8 bytes), a parent span ID, start/end time, a **kind** and attributes.
- **Span kinds:** `SERVER` (I received a request), `CLIENT` (I made a call), `INTERNAL`, `PRODUCER`/`CONSUMER` (messaging).
- **Context propagation:** the caller sends `traceparent: 00-<trace-id>-<span-id>-01` (W3C Trace Context) in the HTTP headers; the callee continues the same trace. Break this and you get "orphan" traces. That is the #1 tracing bug in real life.
- **Errors:** a span has a status (`UNSET`, `OK`, `ERROR`). By OpenTelemetry convention, a **4xx on a SERVER span is not an error** (the caller's fault); 5xx is.

## 5. OpenTelemetry (OTel), the vendor-neutral standard
- **API + SDK** per language, **semantic conventions** (standard attribute names such as `http.request.method`, `service.name`), the **OTLP** protocol, and the **Collector** (receive → process → export).
- Dynatrace accepts OTLP natively and builds its **Semantic Dictionary** on OTel names. OneAgent and OTel are complementary: OneAgent instruments automatically with no code changes; OTel is portable and lets you add business context.

## 6. Metrics details that bite
- **Temporality.** *Cumulative* = "total since start" (Prometheus style). *Delta* = "since last report". **Dynatrace's OTLP endpoint needs delta for counters and histograms.** TrailKart configures this explicitly; see `labs/trailkart/trailkart/telemetry.py`.
- **Cardinality.** Every unique combination of dimension values is a separate time series. Putting `user_id` or `order_id` on a metric creates millions of series: slow, expensive, and often dropped. High-cardinality detail belongs in spans, logs or bizevents.
- **Percentiles don't average.** The average of p95s is meaningless. Aggregate raw data, then compute the percentile.

## 7. SLIs, SLOs, error budgets (preview of Module 13)
- **SLI**: a measurement of good behaviour, e.g. % of checkout requests that succeed in < 1 s.
- **SLO**: the target, e.g. 99.5% over 28 days.
- **Error budget**: the allowed bad (0.5%). Spend it on releases and experiments; when it's gone, slow down.

## Hands-on: see telemetry with your own eyes (no Dynatrace yet)
```bash
cd labs/trailkart
pip install -r requirements.txt
pytest tests -q                       # 12 tests: one trace across 3 services, errors, logs, delta metrics
docker compose up --build             # the collector prints every batch it receives
curl -s localhost:8001/products | head -c 200
curl -s -X PUT localhost:8003/chaos -H 'content-type: application/json' -d '{"latency_ms":800,"failure_rate":0.3}'
```
Read `tests/test_trailkart.py`: each test is one idea from this module, proven.

## Pro tips & traps
- "We have logs" is not observability if they can't be joined to traces. Make sure every log line carries `trace_id`/`span_id` (TrailKart does).
- Decide **service names** early and keep them stable: `service.name` is the key to everything.
- Sampling saves money but loses detail. Dynatrace OneAgent and OTel both sample; know which you're looking at before you count requests from traces.

## Check yourself
<details><summary>1. Checkout is slow for some users. Which signal tells you WHERE the time goes?</summary>Traces/spans: the slowest span in the trace shows the step (e.g. the payment gateway call).</details>
<details><summary>2. Your payments service returns 402 "card declined". Should its server span be marked as an error?</summary>No. 4xx on a SERVER span leaves status UNSET by convention. It's a business outcome. Track it with an attribute or a business event instead.</details>
<details><summary>3. Why is adding order_id as a metric dimension a bad idea?</summary>Cardinality: one time series per order. Put it on spans, logs or business events instead.</details>
<details><summary>4. A colleague averages the p95 latency of 10 hosts to get "service p95". What's wrong?</summary>Percentiles can't be averaged. Compute p95 over the combined raw data, which `percentile()` in DQL does.</details>

## Sources
- OpenTelemetry concepts: https://opentelemetry.io/docs/concepts/
- W3C Trace Context: https://www.w3.org/TR/trace-context/
- Google SRE book, monitoring distributed systems: https://sre.google/sre-book/monitoring-distributed-systems/
- Dynatrace OTLP metrics ingest (delta requirement): https://docs.dynatrace.com/docs/ingest-from/opentelemetry/otlp-api/ingest-otlp-metrics
