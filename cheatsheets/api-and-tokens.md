# APIs and tokens cheatsheet

## Hosts
| Host | For |
|---|---|
| `https://<env-id>.live.dynatrace.com` | `/api/v2/...` (problems, events, ingest), `/api/v2/otlp`, DynaKube `apiUrl` (`.../api`) |
| `https://<env-id>.apps.dynatrace.com` | UI, `/platform/...` APIs (Grail query, automation…), Monaco platform resources, MCP |
| `https://sso.dynatrace.com/sso/oauth2/token` | OAuth token endpoint |

## Credentials
| Kind | Prefix | Header |
|---|---|---|
| Classic access token | `dt0c01.` | `Authorization: Api-Token <token>` |
| Platform token | `dt0s16.` | `Authorization: Bearer <token>` |
| OAuth access token | – | `Authorization: Bearer <token>` (expires in 300 s) |

New classic access tokens can't be created in Latest Dynatrace; existing ones keep working.

## Common endpoints
| Endpoint | Method | Scope / permission | Notes |
|---|---|---|---|
| `/api/v2/otlp/v1/{traces,metrics,logs}` | POST | `openpipeline:{traces,metrics,logs}:ingest` (classic: `openTelemetryTrace.ingest`, `metrics.ingest`, `logs.ingest`) | HTTP/protobuf only, delta metrics |
| `/api/v2/logs/ingest` | POST | `logs.ingest` | 204 ok, 200 partial; retry 429/502/503/504 |
| `/api/v2/metrics/ingest` | POST | `metrics.ingest` | line protocol, `text/plain`; 202 ok, 400 = some lines invalid |
| `/api/v2/events/ingest` | POST | `events.ingest` | `eventType`, `title`, `entitySelector`, `properties` (≤ 100), `timeout` (≤ 360 min) |
| `/api/v2/bizevents/ingest` | POST | `openpipeline:bizevents:ingest` / `bizevents.ingest` | JSON or CloudEvents, ≤ 5 MB |
| `/api/v2/problems` | GET | `problems.read` | `pageSize` ≤ 500; with `nextPageKey` send only it and `fields` |
| `/platform/storage/query/v1/query:execute` | POST | `storage:buckets:read` + `storage:<table>:read` | returns `requestToken` |
| `/platform/storage/query/v1/query:poll` | GET | same | `request-token`, `request-timeout-milliseconds` |

## Metric line protocol
```text
mymetric,team=teamA,businessapp=hr 1000 1609459200000
cpu.temperature,hostname=hostA,cpu=1 gauge,min=17.1,max=17.3,sum=34.4,count=2
new_user_count,region=EAST count,delta=50
```

## OTel SDK environment
```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://<env-id>.live.dynatrace.com/api/v2/otlp
OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer%20<platform-token>"
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
```

## OAuth client credentials
```bash
curl -s -X POST https://sso.dynatrace.com/sso/oauth2/token \
  -d grant_type=client_credentials -d client_id=... -d client_secret=... \
  -d scope="storage:logs:read storage:buckets:read" -d resource="urn:dtaccount:<account-uuid>"
```

## Errors → first check
| Error | Check |
|---|---|
| 401 | header scheme (`Api-Token` vs `Bearer`), expired OAuth token |
| 403 | scope/permission; for Grail both bucket **and** table permission |
| 404 | wrong host (`.live.` vs `.apps.`) or path |
| 413 | payload too large: batch smaller |
| 429 | back off, honour `Retry-After` |
