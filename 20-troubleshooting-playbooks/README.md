# Module 20: Troubleshooting playbooks and drills

> **Goal:** a repeatable method for incidents, playbooks for the most common failures (of your apps *and* of your monitoring), and blind drills to practise until it's routine.

## 1. The method (use it every time)
1. **Impact**: who is affected, since when, how badly? (problem impact, RUM, SLO burn, bizevents)
2. **Scope**: one endpoint, one service, one host, one region, everything?
3. **Change**: what changed just before? (deployment and configuration events, Module 11)
4. **Follow the dependency**: from the symptom down the trace's critical path to the deepest failing/slow span.
5. **Evidence**: traces + logs + metrics agree? Write down the query that proves it.
6. **Mitigate first, fix second**: roll back, scale, fail over, toggle the feature flag, then find the bug.
7. **Write it up**: a Notebook with the query trail becomes the postmortem.

## 2. Application playbooks
| Symptom | First query / view | Usual causes |
|---|---|---|
| Service slow | trace critical path; slowest spans by name | slow dependency (DB, external API), N+1, lock contention, GC, CPU throttling |
| Error rate up | failed traces → deepest failing span; logs for those traces | dependency failing, bad deploy, config/secret change, expired certificate |
| Throughput dropped | requests/min vs last week; RUM; bizevents | upstream outage, DNS, load balancer, broken frontend, bot block |
| Pod restarts | Kubernetes app events; container memory vs limit | OOMKilled, failing liveness probe, crash on startup |
| Host saturated | Infrastructure & Operations; process breakdown | runaway process, noisy neighbour, undersized node |

Slowest span names in a service:
```dql
fetch spans, from: -30m
| filter service.name == "checkout"
| summarize p95 = percentile(duration, 95), calls = count(), by: { span.name, span.kind }
| sort p95 desc
| limit 10
```
Errors, with the deepest failing service first:
```dql
fetch spans, from: -30m
| filter span.status_code == "error"
| summarize failed = count(), by: { service.name, span.name }
| sort failed desc
```
Logs for one trace:
```dql
fetch logs, from: -1h
| filter trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
| sort timestamp asc
| fields timestamp, service.name, loglevel, content
```

## 3. Monitoring playbooks (when the data itself is the problem)
| Symptom | Check |
|---|---|
| Host/process missing | OneAgent installed and connected? Process restarted after install (for deep monitoring)? Monitoring mode? Network path to ActiveGate/cluster? |
| Kubernetes pods not instrumented | Operator and webhook running? Namespace selected by the DynaKube? Pods created *after* the webhook started? (Module 04) |
| OTel data missing | `.live.` host and `/api/v2/otlp` path? HTTP/protobuf (not gRPC)? Token permission? Collector logs (`debug` exporter)? |
| OTel metrics missing | cumulative temporality → switch to delta / `cumulativetodelta`; summaries unsupported; `dt.` prefix dropped |
| Logs missing | ingest response (`200` = partial), OpenPipeline route order, a Drop processor, bucket permissions |
| Query returns nothing | timeframe? field name (`describe`)? bucket **and** table permission? segment filtering it out? |
| Workflow HTTP call fails | host in the external-requests allowlist? credentials in the vault? |
| No root cause on a problem | broken trace propagation, missing `service.name`, unmonitored dependency |

## 4. Blind drills with TrailKart
[`drill.py`](drill.py) injects a random fault through the services' `/chaos` endpoints and **hides the answer** until you've found it:
```bash
cd labs/trailkart && docker compose up -d && python loadgen.py &      # traffic, Module 01/07
cd ../../20-troubleshooting-playbooks
python drill.py start      # a random scenario; wait 5-10 minutes
# ...investigate in Dynatrace: impact, scope, root cause, evidence...
python drill.py hint       # if stuck
python drill.py reveal     # check yourself
python drill.py reset
```
Scenarios cover a slow dependency, a failing dependency, a slow database, N+1 queries, and two symptoms with one cause. `python -m pytest -q` (5 tests) checks the drill logic without running services.

Manual drills to add yourself:
- `docker compose stop payments`: a dependency disappears. What do checkout and storefront return, and how quickly does Dynatrace raise a problem?
- Restart the collector with a wrong token: how do you notice that *monitoring* is broken, not the app?
- Ship a "bad release": send a deployment event (Module 11), then turn on failures. Does the problem point at the deployment?

### Scoring a drill
| | Points |
|---|---|
| Impact stated with numbers (error %, latency, users/orders) | 2 |
| Correct root-cause service | 3 |
| Correct mechanism (slow call, errors, N+1, DB) | 2 |
| Evidence: a query or trace link that proves it | 2 |
| Time to answer under 15 minutes | 1 |

## Check yourself
<details><summary>1. Storefront and checkout both show errors. Payments is fine in its own error metric. Where do you look?</summary>The deepest failing span in failed traces. If payments' spans succeed, the failure is in checkout (e.g. its DB or its handling of payments' responses), and storefront's errors are symptoms.</details>
<details><summary>2. Your query on spans returns nothing, but the Services app shows traffic. Three checks?</summary>Timeframe, field names (`describe spans`), permissions (bucket + table) or a segment filter.</details>
<details><summary>3. What do you do before finding the bug in a bad release?</summary>Mitigate: roll back or disable the feature, then investigate.</details>
