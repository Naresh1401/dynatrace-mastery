# TrailKart: the lab application

A small fictional outdoor-gear store, built to produce realistic telemetry for every module. Three FastAPI services instrumented with OpenTelemetry, a chaos switch for faults, a load generator, and the Dynatrace distribution of the OpenTelemetry Collector.

```mermaid
flowchart LR
  L[loadgen.py] -->|GET /products, POST /checkout| S[storefront :8001]
  S -->|GET /products, POST /orders| C[checkout :8002]
  C -->|SELECT / UPDATE| D[(SQLite inventory)]
  C -->|POST /charge| P[payments :8003]
  P -->|authorize card| G[(fake gateway)]
  S & C & P -->|OTLP/HTTP| O[OTel Collector] -->|debug or Dynatrace| X[(output)]
```

## Run it
| Mode | Command | Needs |
|---|---|---|
| Tests only | `pip install -r requirements.txt && pytest tests -q` | Python 3.12 |
| Local stack, telemetry printed | `docker compose up --build` | Docker |
| Send to Dynatrace | `cp .env.example .env` (fill it in), then `COLLECTOR_CONFIG=dynatrace docker compose up --build` | a trial + platform token |
| Without Docker | `python -m trailkart.serve payments` / `checkout` / `storefront` in three terminals, `TRAILKART_CONSOLE=1` to print telemetry | Python |

`.env` needs `DT_ENDPOINT` (`https://<env-id>.live.dynatrace.com/api/v2/otlp`, the `.live.` host) and `DT_PLATFORM_TOKEN` (platform token with `openpipeline:traces:ingest`, `openpipeline:metrics:ingest`, `openpipeline:logs:ingest`). Never commit `.env`.

Try it:
```bash
curl -s localhost:8001/products
curl -s -X POST localhost:8001/checkout -H 'content-type: application/json' \
  -d '{"customer_id":"cust-001","items":[{"sku":"TK-TENT-2P","qty":1}],"card_last4":"4242"}'
python loadgen.py --rps 2          # steady background traffic (Ctrl+C to stop)
```

## The catalogue and business rules
- 6 SKUs. `TK-LANTERN-01` is always out of stock → **409**. Unknown SKU → **404**. Invalid input → **422**.
- Card `0000` is always declined: payments answers **402**, checkout records the order as `declined`, storefront answers **402**. A decline is a business outcome, **not** an error span.
- Payments gateway failure → payments **502** → checkout and storefront **502**. Checkout unreachable → storefront **503**.

## Chaos
Each of `checkout` and `payments` exposes `GET/PUT /chaos`:
| Setting | Range | Effect |
|---|---|---|
| `latency_ms` | 0–30000 | delay on the slow step (payments: gateway call; checkout: product query) |
| `failure_rate` | 0–1 | payments only: probability the gateway call fails |
| `n_plus_one` | bool | checkout only: one product query per cart item |
```bash
curl -X PUT localhost:8003/chaos -H 'content-type: application/json' -d '{"latency_ms":1500,"failure_rate":0.2}'
curl -X PUT localhost:8003/chaos -H 'content-type: application/json' -d '{}'      # off
```
For blind practice use `20-troubleshooting-playbooks/drill.py`.

## The telemetry
| Signal | What you get |
|---|---|
| **Traces** | one trace per request across all three services (W3C propagation); SERVER spans with stable HTTP semconv (`http.request.method`, `http.route`, `http.response.status_code`); CLIENT spans for HTTP calls, DB calls (`db.system.name`, `db.namespace`, `db.collection.name`, `db.operation.name`, `db.query.text`) and the gateway (`authorize card`, `server.address`); business attributes `trailkart.customer.id`, `trailkart.order.id`, `trailkart.payment.amount_cents` |
| **Metrics** (delta temporality for counters/histograms) | `trailkart.orders` (by `order.outcome`), `trailkart.order.value`, `trailkart.payments.charges`, `trailkart.payments.gateway.duration`, plus the HTTP server/client duration metrics from instrumentation |
| **Logs** | OTel log records **and** JSON on stdout, each with `trace_id`/`span_id`; `order placed` records carry `event.type=trailkart.order.placed` for business events (Module 17) |
| **Resource** | `service.name`, `service.namespace=trailkart`, `service.version`, `deployment.environment.name` |

## Code map
| File | What's in it |
|---|---|
| `trailkart/telemetry.py` | per-service tracer/meter/logger providers, delta temporality, OTLP/console/test exporters, log bridge |
| `trailkart/storefront.py`, `checkout.py`, `payments.py` | the services |
| `trailkart/chaos.py` | fault injection |
| `trailkart/serve.py` | `python -m trailkart.serve <service>` |
| `trailkart/__init__.py` | opts in to stable HTTP semantic conventions (`OTEL_SEMCONV_STABILITY_OPT_IN=http`) |
| `tests/` | 12 tests: the stack wired in-process with in-memory exporters |
| `collector/local.yaml`, `collector/dynatrace.yaml` | Collector configs (validated with the real collector's `validate` command) |
| `loadgen.py` | traffic mix: browse, good orders, declines, out-of-stock, unknown SKU, invalid input |
