# Module 23: Interview prep

> **Goal:** answer Dynatrace and observability interview questions clearly, at the level the role needs, with your own stories.

## How to answer
- **Concept → how Dynatrace does it → when you'd use it → a story.** "Delta temporality means… Dynatrace only ingests delta counters over OTLP… so in our Collector we added `cumulativetodelta`… when we didn't, dashboards were empty."
- Use current names but know the old ones: "Dynatrace Intelligence, formerly Davis AI".
- Say what you'd check, not just what you know.

## Fundamentals
<details><summary>1. Monitoring vs observability?</summary>Monitoring checks known failure modes (dashboards, thresholds). Observability lets you ask new questions about unknown failures from the telemetry you collect (traces, logs, metrics, events, with context). Dynatrace adds topology and causal AI on top.</details>
<details><summary>2. What are OneAgent and ActiveGate?</summary>OneAgent: one agent per host (or injected in Kubernetes) that auto-discovers and instruments processes and collects host, process, trace and log data. ActiveGate: a proxy/routing and extension/remote-monitoring component between agents/sources and Dynatrace; in SaaS you use Environment ActiveGates.</details>
<details><summary>3. What is Grail and why does it matter?</summary>Dynatrace's data lakehouse: logs, metrics, spans, events, bizevents, entities in one store, queried with DQL, schema-on-read, with buckets for retention and permissions. One query language across all data, no pre-indexing decisions.</details>
<details><summary>4. What's Smartscape?</summary>The real-time topology model (hosts, processes, services, applications, Kubernetes objects and their relationships). Causal root-cause analysis follows it.</details>
<details><summary>5. OneAgent monitoring modes?</summary>Full-Stack (code-level, traces), Infrastructure (host/process/infra), Discovery (lightweight, DPS Foundation & Discovery).</details>

## DQL (expect live coding)
<details><summary>6. Top 5 services by error logs in the last hour.</summary>

```dql
fetch logs, from: -1h
| filter loglevel == "ERROR"
| summarize errors = count(), by: { service.name }
| sort errors desc
| limit 5
```
</details>
<details><summary>7. p95 latency per endpoint for checkout, in milliseconds.</summary>

```dql
fetch spans, from: -1h
| filter service.name == "checkout" and span.kind == "server"
| summarize p95 = percentile(duration, 95), by: { endpoint.name }
| fieldsAdd p95_ms = p95 / 1000000
| sort p95_ms desc
```
</details>
<details><summary>8. Extract the order ID from "order o-123 placed" log lines.</summary>

```dql
fetch logs, from: -1h
| filter matchesPhrase(content, "placed")
| parse content, "LD 'order ' LD:order_id ' placed'"
| fields timestamp, order_id
```
</details>
<details><summary>9. Why might your problem count be double the Problems app?</summary>Duplicates: filter `not(dt.davis.is_duplicate)`.</details>
<details><summary>10. `filter` vs `filterOut` with nulls?</summary>`filterOut cond` keeps records where `cond` is null; `filter not(cond)` drops them. Matters for optional fields.</details>

## Platform and data
<details><summary>11. Walk me through getting OTel traces from a Python app into Dynatrace.</summary>SDK + auto-instrumentation, OTLP/HTTP protobuf exporter to `https://<env>.live.dynatrace.com/api/v2/otlp` (or via the Dynatrace Collector), Bearer platform token with `openpipeline:traces:ingest`, resource attributes (`service.name`, namespace, environment), W3C propagation; metrics with delta temporality; check the semconv opt-in for stable HTTP names.</details>
<details><summary>12. What is OpenPipeline and give an example of using it.</summary>The ingest processing layer for logs, events, spans, metrics, bizevents, etc.: routing (first match), then fixed stages (processing, Smartscape, permission, allocation, bucket assignment, metric extraction, Davis, data extraction). Example: route payment logs to a pipeline that masks card numbers, extracts an error-count metric, sets the security context, and stores them in a 1-year bucket.</details>
<details><summary>13. How do you control who sees which logs?</summary>IAM policies with bucket and table permissions, plus record-level `dt.security_context` set in OpenPipeline's Permission stage and matched in policy conditions. Segments only filter views.</details>
<details><summary>14. How would you reduce Dynatrace cost without losing visibility?</summary>Drop noise at ingest, extract metrics for dashboards/alerts, right-size retention per bucket, choose OneAgent modes deliberately, narrow heavy queries, allocate cost to teams and review top consumers.</details>
<details><summary>15. Platform token vs classic access token vs OAuth client?</summary>Classic: `Api-Token`, scopes, environment API on `.live.`, can't be newly created in Latest Dynatrace. Platform token: `Bearer`, IAM permissions of its owner, platform services on `.apps.` (and ingest). OAuth client: machine-to-machine via client credentials, 5-minute access tokens.</details>

## Alerting, SLOs, automation
<details><summary>16. How does Dynatrace reduce alert noise?</summary>Auto-baselining for detection, then causal analysis over topology groups related events into one problem with a root cause; alerting profiles and workflows route only what matters.</details>
<details><summary>17. Explain the auto-adaptive threshold.</summary>7 days of per-minute reference data, baseline = p99, fluctuation = IQR, threshold = baseline + n × IQR, recomputed daily per entity; an event when 3 of 5 minutes violate (configurable).</details>
<details><summary>18. What's a burn rate, and how would you alert on SLOs?</summary>Speed of error-budget consumption: (100 − SLI) / (100 − target). Multi-window alerts: e.g. 14.4× over 1 h and 5 min (page), 6× over 6 h and 30 min (page), 1× over 3 d and 6 h (ticket).</details>
<details><summary>19. How would you stop bad releases automatically?</summary>Send deployment events; run Site Reliability Guardian (or a workflow gate) after deploy with objectives on errors, latency, throughput, new vulnerabilities; CI fails/rolls back on a failed result.</details>
<details><summary>20. Design an auto-remediation workflow safely.</summary>Problem trigger with narrow filters → enrich (DQL, deployment check) → notify → **approval** step → action (restart/scale/rollback) → record an event → verify recovery; idempotent, least-privilege credentials, rollout gradually.</details>

## Kubernetes
<details><summary>21. Kubernetes deployment options with the Operator?</summary>Platform monitoring only; plus application observability (code modules injected into pods); plus full-stack (cloud-native full-stack with host monitoring). Configured in a DynaKube (v1beta6 at Operator 1.11). classicFullStack is deprecated.</details>
<details><summary>22. Pods aren't instrumented after installing the Operator. Why?</summary>Pods created before the webhook ran, namespace not selected, webhook not running, or injection disabled by annotation/label. Restart the workloads after checking.</details>

## Scenario questions
- *"Checkout is slow since 10:00. Go."* Use the Module 20 method: impact → scope → change → critical path → evidence → mitigate.
- *"Logs cost doubled this month."* Which buckets/sources grew (query consumption and ingest by source) → noisy source → drop/sample at ingest, retention, metric extraction → allocate cost to the owner.
- *"A team wants to send data from a SaaS tool that only has webhooks."* Bizevent/log ingest API via a workflow or small relay; OpenPipeline to shape it; or OTLP via the Collector.
- *"Migrate from management zones and classic dashboards."* Inventory, map MZs to segments (filtering) + IAM policies (access), rebuild dashboards in the new app with DQL, config as code, run both in parallel, then retire.

## Your stories (prepare 3)
Use the capstone and drills: a root cause you found, a noisy alert you fixed, a cost you cut, an automation you built. For each: situation, what you did in Dynatrace (name the queries/apps), result with a number.
