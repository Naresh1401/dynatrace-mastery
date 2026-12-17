# Module 07: Distributed tracing and OpenTelemetry

> **Goal:** read traces like a pro, get OpenTelemetry data into Dynatrace correctly the first time, and know when to use OneAgent, OTel, or both.

## 1. Two ways traces get in

| | **OneAgent** | **OpenTelemetry** |
|---|---|---|
| Effort | install, restart processes | add SDK/agent + exporter config (or the Collector) |
| Code changes | none | none with auto-instrumentation; some for custom spans |
| Depth | code-level (method hotspots, CPU, exceptions), automatic service detection | what the instrumentation libraries emit, plus your custom spans and attributes |
| Portability | Dynatrace only | any backend |
| Business context | via request attributes / capture rules | add attributes in code where the context lives |

Real environments use **both**: OneAgent for breadth and depth, OTel where OneAgent can't go (unsupported runtimes, serverless, third-party SaaS emitting OTLP) or where teams standardise on OTel. Keep **W3C Trace Context** propagation intact across both so traces stay connected.

## 2. Reading a trace (Distributed Tracing app)
1. Start from the **root span** (the request as the user experienced it). Check total duration and status.
2. Find the **critical path**: the chain of spans that determines total time. Optimise there; parallel branches off the path don't matter.
3. Look for: one slow span (dependency), many short identical spans (**N+1**), gaps (time spent in code with no span: CPU, locks, GC), retries, errors that are swallowed and re-thrown.
4. Jump to **logs for this trace** and to the **service** for "is this one request or all requests?"

TrailKart exercises all of this: `latency_ms` makes `authorize card` the critical path; `n_plus_one` creates one `SELECT products` span per cart item.

## 3. Services, endpoints, failures
- Dynatrace groups server spans into **services** and **endpoints** (`endpoint.name`, e.g. `POST /checkout`), and computes RED metrics for them.
- **Failure detection**: by default, 5xx on server spans counts as failure; 4xx doesn't. You can adjust failure detection rules per service (e.g. count 404 on an internal API as failure, or ignore an expected exception).
- Field names on spans in Grail (Semantic Dictionary): `span.kind` (`server`, `client`, ...), `duration` (nanoseconds), `start_time`, `end_time`, `trace.id`, `span.id`, `span.parent_id`, `span.status_code`, `service.name`, `endpoint.name`, `http.response.status_code`, `db.query.text`... The newer `transaction.is_failed` / `transaction.is_root_span` fields replace the deprecated `request.is_failed` / `request.is_root_span`.

## 4. Sending OpenTelemetry to Dynatrace: the rules
| Rule | Detail |
|---|---|
| **Endpoint** | `https://<env-id>.live.dynatrace.com/api/v2/otlp` + `/v1/traces`, `/v1/metrics`, `/v1/logs` (or via an Environment ActiveGate: `https://<ag>:9999/e/<env-id>/api/v2/otlp`) |
| **Host** | `.live.`, not `.apps.` (`.apps.` gives 404) |
| **Protocol** | **OTLP/HTTP with binary protobuf only**: no gRPC, no JSON. `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`. Use a Collector if a source only speaks gRPC |
| **Auth** | `Authorization: Bearer <platform token>` with `openpipeline:traces:ingest`, `openpipeline:metrics:ingest`, `openpipeline:logs:ingest` (classic tokens: `Api-Token` with `openTelemetryTrace.ingest`, `metrics.ingest`, `logs.ingest`) |
| **Metric temporality** | **delta** for counters and histograms (`OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta`). Cumulative counters and histograms aren't ingested; summaries aren't supported; exponential histograms keep only min/max/sum/count |
| **Limits (metrics)** | 4 MB and 15,000 data points per request; 50 dimensions per data point (100 with advanced OTLP dimensions); `dt.` metric prefix reserved |

The minimal environment for any OTel SDK:
```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://<env-id>.live.dynatrace.com/api/v2/otlp
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer%20<platform-token>"
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
OTEL_SERVICE_NAME=checkout
```

## 5. The OpenTelemetry Collector (Dynatrace distribution)
- Dynatrace ships its own **Dynatrace OTel Collector** build (container `ghcr.io/dynatrace/dynatrace-otel-collector/dynatrace-otel-collector`). Each minor version is supported for three months; Dynatrace says the upstream *contrib* build shouldn't be used in production.
- In this repo: `labs/trailkart/collector/dynatrace.yaml`, validated with the real collector binary (`validate` subcommand). In this distribution the exporter is named `otlp_http` (older docs and blogs say `otlphttp`).
- Typical processors: `memory_limiter` (first), `batch` (last), `cumulativetodelta` (safety net for cumulative sources), `k8sattributes` (Kubernetes enrichment), `filter`/`transform` (drop and rename).

## 6. Gotcha found while building this course: old vs stable HTTP attribute names
The Python FastAPI/httpx instrumentations emit the **old** HTTP names (`http.status_code`, `http.method`) unless you set `OTEL_SEMCONV_STABILITY_OPT_IN=http`. Dynatrace's Semantic Dictionary and queries use the **stable** names (`http.response.status_code`, `http.request.method`). TrailKart's tests failed until the opt-in was set (see `labs/trailkart/trailkart/__init__.py`). Check this in every language you instrument.

## 7. Live Debugger (code-level snapshots in production)
Set **non-breaking breakpoints** on running code and capture snapshots (local variables, stack trace, trace context) without stopping or redeploying. Supported for **Java and Node.js**, through OneAgent features, IDE plugins (VS Code, JetBrains) and Git integrations. Billed through the **Code Monitoring** DPS capability. On Kubernetes, enable the ActiveGate `debugging` capability.

## Hands-on: TrailKart → your trial
```bash
cd labs/trailkart && cp .env.example .env     # fill DT_ENDPOINT (.live. host) and DT_PLATFORM_TOKEN
COLLECTOR_CONFIG=dynatrace docker compose up --build
```
Then, in your tenant:
1. **Services**: find `storefront`, `checkout`, `payments`. Is the response-time chart flat?
2. Turn on latency: `curl -X PUT localhost:8003/chaos -H 'content-type: application/json' -d '{"latency_ms":1500}'`. Open a slow trace in **Distributed Tracing** and name the critical-path span.
3. Turn on N+1: `curl -X PUT localhost:8002/chaos -H 'content-type: application/json' -d '{"n_plus_one":true,"latency_ms":40}'`. Find the repeating DB spans.
4. Query it:
```dql
fetch spans, from: -30m
| filter service.name == "checkout" and span.kind == "client" and isNotNull(db.query.text)
| summarize queries = count(), by: { trace.id }
| sort queries desc
| limit 10
```
5. Turn chaos off (`-d '{}'`) and watch the service recover.

## Pro tips & traps
- **Set `service.name` deliberately** (and `service.namespace`, `deployment.environment.name`). Unnamed services become `unknown_service:python`.
- A proxy, API gateway or message queue that drops `traceparent` splits traces in two. Test propagation through every hop.
- High-cardinality span names (`GET /orders/123`) explode endpoints; use the route template (`GET /orders/{id}`).
- Put business context (customer tier, cart value) on the **root span** where it's cheap to query and segment.

## Check yourself
<details><summary>1. Your OTel exporter gets HTTP 404 from Dynatrace. Two likely causes?</summary>The `.apps.` host instead of `.live.`, or a missing `/api/v2/otlp` path. A gRPC exporter pointed at the endpoint fails too: Dynatrace OTLP is HTTP/protobuf only.</details>
<details><summary>2. Counters arrive but show nothing. Why?</summary>They're cumulative. Dynatrace ingests delta counters/histograms only. Set delta temporality in the SDK or add `cumulativetodelta` in the Collector.</details>
<details><summary>3. Each checkout trace has 12 identical `SELECT` spans. What is it and why does it matter?</summary>The N+1 query pattern: one query per item instead of one per order. Latency grows with cart size and the DB takes N times the load.</details>
<details><summary>4. When is OTel the better choice than OneAgent?</summary>Runtimes or platforms OneAgent can't instrument (some serverless, third-party SaaS emitting OTLP), multi-vendor portability requirements, or custom business spans the team wants in code.</details>

## Sources
- OTLP export / endpoints: https://docs.dynatrace.com/docs/ingest-from/opentelemetry/getting-started/otlp-export
- OTLP metrics ingest (temporality, limits): https://docs.dynatrace.com/docs/ingest-from/opentelemetry/otlp-api/ingest-otlp-metrics
- Dynatrace Collector: https://docs.dynatrace.com/latest/ingest/opentelemetry/collector.md · releases: https://github.com/Dynatrace/dynatrace-otel-collector/releases
- Python walkthrough: https://docs.dynatrace.com/docs/ingest-from/opentelemetry/walkthroughs/python
- Live Debugger: https://docs.dynatrace.com/docs/observe/application-observability/live-debugger
