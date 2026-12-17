# Module 08: Logs and OpenPipeline

> **Goal:** get logs in from any source, shape them once at ingest with OpenPipeline, store them in the right bucket for the right time, and query them fast.

## 1. Ways logs get in

| Path | Use for |
|---|---|
| **OneAgent log monitoring** | logs on hosts and in containers where OneAgent runs; auto-detected sources plus configured custom sources |
| **OTLP logs** (`/api/v2/otlp/v1/logs`) | apps using OTel logging, or the Collector's `filelog` receiver |
| **Log ingest API** (`POST /api/v2/logs/ingest`) | anything that can make an HTTP call: scripts, appliances, SaaS webhooks |
| **Log shippers** (Fluent Bit, Fluentd, Logstash, Collector) | existing pipelines you don't want to replace |
| **Cloud integrations** | cloud provider logs forwarded to Dynatrace |

### Log ingest API essentials
- `POST https://<env-id>.live.dynatrace.com/api/v2/logs/ingest`, token scope `logs.ingest`.
- Content types: `text/plain`, `application/json`, `application/jsonl`, `application/x-ndjson`.
- Optional headers: `X-Dynatrace-Attr` (extra attributes for every record), `X-Dynatrace-Options` (`structure=raw|flattened`, SaaS only).
- Responses: `204` all accepted, `200` partially accepted, `400` invalid, `413` too large, `429`/`502`/`503`/`504` → **retry with exponential backoff**. The client in `15-apis-and-config-as-code/dtapi` does exactly that, and its tests prove it.

## 2. Log fields to know (Semantic Dictionary)
`timestamp`, `content` (the message), `loglevel` (e.g. `ERROR`, `INFO`), `status` (normalised: `INFO`, `WARN`, `ERROR`, `NONE`), `log.source`, `log.type`, `trace_id`, `span_id`, `service.name`, `k8s.namespace.name`, `k8s.pod.name`, plus topology references to the host/process that produced it.
**Logs in context**: when `trace_id`/`span_id` are on a log record, Dynatrace links it to the trace both ways. TrailKart's logs carry them (see its tests).

## 3. OpenPipeline: one processing layer for everything
OpenPipeline processes **logs, events (generic, Davis, SDLC), security events, business events, system events, spans, metrics, user events and user sessions**: these are its *configuration scopes*. Find it under **Settings > Process and contextualize > OpenPipeline**.

```mermaid
flowchart LR
  I[Ingest source<br/>OneAgent, API, OTLP...] --> T[Primary Grail<br/>tag rules] --> P[Pre-processing<br/>JSON unwrap, technology bundles] --> R{Routing<br/>first match wins}
  R -->|matches DQL condition| C[Custom pipeline]
  R -->|no match| D[Default pipeline]
  C --> S[(Bucket in Grail)]
  D --> S
```

### Routing
- Routes are evaluated **in order**; first match wins; no match → **Default route**.
- **Dynamic routing** uses a DQL matching condition, e.g. `service.namespace == "trailkart"`.
- **Static routing** (always this pipeline) exists only for custom ingest sources.

### Pipelines
- **Custom** (yours), **ready-made** (created by extensions), **built-in** (Default; plus a "Classic" pipeline for logs and bizevents, which accounts created from September 2026 don't get).

### Stages, in fixed order
| # | Stage | Typical processors |
|---|---|---|
| 1 | **Processing** | DQL processor (parse, fieldsAdd…), Add/Remove/Rename fields, Drop record, Technology bundle, GeoIP lookup |
| 2 | **Smartscape node** | create/update topology nodes from data |
| 3 | **Smartscape edge** | create relationships |
| 4 | **Permission** | `Set dt.security_context` (record-level access control, Module 19) |
| 5 | **Product allocation** | DPS product allocation |
| 6 | **Cost allocation** | DPS cost centre allocation |
| 7 | **Bucket assignment** | which Grail bucket (and so which retention) |
| 8 | **Metric extraction** | counter, value, histogram metrics (and sampling-aware variants) |
| 9 | **Davis** | raise a Davis event from a record |
| 10 | **Data extraction** | business event, SDLC event extraction |

The order is fixed, so a field you add in **Processing** is available to every later stage.

## 4. Grail buckets and retention

| Built-in bucket | Holds | Retention |
|---|---|---|
| `default_logs` | logs | 35 days |
| `default_events` | events | 35 days |
| `default_bizevents` | business events | 35 days |
| `default_spans` | spans | 10 days |
| `default_metrics` | metrics | 15 months |
| `default_securityevents` | security events | 1 year |
| `default_securityevents_builtin` | built-in security events | 3 years |
| `default_user_events` / `default_user_sessions` | RUM | 35 days |
| `dt_system_events` | system events | 1 year |

- **Custom buckets**: retention from 1 day to 10 years (plus an extra week), up to 250 per environment, names 3–100 characters of lowercase letters, digits, `_` and `-`, starting with a letter. Names can't be changed later.
- Built-in buckets (`default_*`, `dt_*`) can't be modified. List them with `fetch dt.system.buckets`.
- Retention is a cost and compliance decision: keep audit logs for years, debug logs for days.

## 5. Masking sensitive data
Mask **at ingest** in the Processing stage (replace card numbers, emails, tokens) so the data never lands in Grail. Masking at query time is too late: the data is already stored and visible to anyone with access.

## Hands-on: design TrailKart's log pipeline (trial)
With TrailKart sending logs (Module 07):
1. **Route**: new route `service.namespace == "trailkart"` → new pipeline `trailkart`.
2. **Processing**: drop `DEBUG` records. TrailKart logs carry `trailkart.order.id` as an attribute, so check it's there with `fetch logs | filter service.namespace == "trailkart" | limit 5`.
3. **Metric extraction**: a counter metric of ERROR records, split by `service.name`, so you can alert on it cheaply instead of scanning logs.
4. **Data extraction**: a **business event** from records with `event.type == "trailkart.order.placed"` (Module 17 builds on this).
5. **Bucket assignment**: send TrailKart logs to `trailkart_logs_90d` (created with Monaco or Terraform in Module 15).
6. Verify:
```dql
fetch logs, from: -30m
| filter service.namespace == "trailkart"
| summarize records = count(), by: { dt.system.bucket, loglevel }
```

## Log analytics patterns
```dql
fetch logs, from: -1h
| filter loglevel == "ERROR"
| summarize errors = count(), sample = takeFirst(content), by: { service.name }
| sort errors desc
```
```dql
fetch logs, from: -24h
| filter matchesPhrase(content, "connection refused")
| makeTimeseries hits = count(), by: { k8s.namespace.name }, interval: 15m
```

## Pro tips & traps
- **Decide routing before volume arrives.** Re-routing later doesn't move data already stored.
- **Parse at ingest, not in dashboards.** Fields extracted once are cheap to query forever.
- **Extract metrics for alerting.** Alerting on a metric is cheaper and faster than repeatedly scanning logs.
- Drop noise (health checks, chatty DEBUG) in the pipeline. You pay for what you ingest and retain.

## Check yourself
<details><summary>1. A route for `k8s.namespace.name == "payments"` never matches, although payments logs arrive. Most likely?</summary>An earlier route matches first (first match wins), or those records lack the field at routing time (it's added later or named differently). Check route order and the raw record.</details>
<details><summary>2. Where should card numbers be masked and why?</summary>In the OpenPipeline Processing stage at ingest, so the raw value is never stored in Grail.</details>
<details><summary>3. Logs must be kept for 400 days for audit. How?</summary>A custom logs bucket with ~400-day retention, and a Bucket assignment processor routing those logs to it.</details>
<details><summary>4. Which stage would you use to alert cheaply on payment errors in logs?</summary>Metric extraction: create a counter metric from matching log records, then alert on the metric.</details>

## Sources
- OpenPipeline data flow: https://docs.dynatrace.com/docs/platform/openpipeline
- Stages and processors: https://docs.dynatrace.com/latest/ingest/openpipeline/stages-and-processors.md
- Organise data in Grail (buckets): https://docs.dynatrace.com/latest/operate/setup.md
- Log ingest API: https://docs.dynatrace.com/docs/dynatrace-api/environment-api/log-monitoring-v2/post-ingest-logs
