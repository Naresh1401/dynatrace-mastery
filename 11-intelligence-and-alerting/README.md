# Module 11: Dynatrace Intelligence, problems and alerting

> **Goal:** understand how Dynatrace turns millions of signals into a few problems with a root cause, tune what raises an alert, and route the right alerts to the right people.

## 1. Names first
- **Dynatrace Intelligence** is the AI layer: predictive, causal, generative and agentic AI. Until January 2026 it was called **Davis AI**. Field names still say `davis` (`dt.davis.problems`, `dt.davis.is_duplicate`), and so do many docs and colleagues.
- In December 2025 the **Davis Anomaly Detection** app became **Anomaly Detection**, and "anomaly detectors" became **custom alerts**.
- **Dynatrace Assist** is the conversational interface (ask questions, generate queries). Generative features include natural language → DQL, "explain this query" and troubleshooting-guide suggestions. Rate limits: 25 questions per user and 60 per environment per rolling 15 minutes.

## 2. Events vs problems
```mermaid
flowchart LR
  S[Signals<br/>metrics, logs, spans, events] --> E[Events<br/>an anomaly on one entity]
  E --> C{Causal analysis<br/>over Smartscape}
  C --> P[One problem<br/>root cause + affected entities + impact]
  P --> N[Notification / Workflow]
```
- An **event** is "something abnormal happened to this entity" (a slowdown on `checkout`, a CPU saturation on a host).
- A **problem** groups related events using **topology**: if `payments` is slow, and `checkout` and `storefront` are slow *because they call it*, that's one problem with `payments` as root cause, not three alerts.
- That's the core value: **fewer, better alerts**. Dynatrace's causal analysis follows Smartscape relationships (calls, runs on, belongs to), so the quality of the topology directly drives the quality of root cause.

Problem records in Grail (Semantic Dictionary): `display_id` (e.g. `P-2412345`), `event.name`, `event.category`, `event.status`, `event.start`, `event.end`, `smartscape.affected_entities`, `root_cause.smartscape_entity`. Older tenants and docs use `affected_entity_ids` and `root_cause_entity_id`, now deprecated.

```dql
fetch dt.davis.problems, from: -7d
| filter not(dt.davis.is_duplicate)
| filter event.status == "ACTIVE"
| fields display_id, event.name, event.category, event.start
| sort event.start desc
```

## 3. How anomalies are detected
| Method | Idea | Good for |
|---|---|---|
| **Auto-adaptive threshold** | learns a baseline from the last 7 days and alerts on deviation | most service and infrastructure metrics; zero config |
| **Static threshold** | you pick the number | hard limits (disk 95%, SLA response time) |
| **Seasonal baseline** | learns daily/weekly patterns | traffic that differs by hour or weekday |

Built-in detection already covers services (response time, failure rate, load), infrastructure (CPU, memory, disk, availability) and RUM. You add **custom alerts** in the Anomaly Detection app, defined by a DQL query, for anything else: a business KPI, a log-derived metric, a queue depth.

### The auto-adaptive threshold, exactly as documented
- **Reference data**: the metric's per-minute values from the previous 7 days, recomputed daily per entity.
- **Baseline** = the 99th percentile of the reference data.
- **Signal fluctuation** = the interquartile range (p75 − p25).
- **Threshold** = baseline + *n* × signal fluctuation.
- **Raised** when 3 of the minutes in a sliding 5-minute window violate it (both configurable; window up to 60 minutes).

**Lab:** [`labs/adaptive_threshold.py`](labs/adaptive_threshold.py) reproduces these rules so you can reason about *why* an alert did or didn't fire and try settings offline:
```bash
cd 11-intelligence-and-alerting/labs
python adaptive_threshold.py          # demo: baseline 239.3, IQR 30.1, threshold 299.6, event at 10:02
python -m pytest -q                   # 7 tests
```
Try: raise *n* from 1 to 3. How many minutes of the demo spike now violate? Change the window to 3-of-10. What do you trade?

## 4. Feeding events in
Push your own events with the Events API (`POST /api/v2/events/ingest`, `.live.` host). Event types include `CUSTOM_DEPLOYMENT`, `CUSTOM_CONFIGURATION`, `CUSTOM_INFO`, `CUSTOM_ANNOTATION`, `CUSTOM_ALERT`, `ERROR_EVENT`, `PERFORMANCE_EVENT`, `RESOURCE_CONTENTION_EVENT`, `AVAILABILITY_EVENT`, `MARKED_FOR_TERMINATION`. Up to 100 properties; `timeout` (minutes) defaults to 15, max 360.

**Deployment events matter most**: when a problem starts right after a deployment on the root-cause entity, that's usually your answer. Send one from every pipeline:
```python
from dtapi import EnvironmentApi
api = EnvironmentApi("https://<env-id>.live.dynatrace.com", "<token with events.ingest>")
api.mark_deployment('type(SERVICE),entityName.equals("checkout")', version="2026.12.16-1")
```
(`15-apis-and-config-as-code/dtapi`, tested.)

## 5. Getting alerts to people
1. **Alerting profiles** filter which problems matter to a team (by severity/category, tags, delay before notifying), e.g. "payments team: only `ERROR` and `AVAILABILITY` on services tagged `team:payments`, after 5 minutes".
2. **Delivery**: classic problem notifications (email, Slack, Jira, webhooks…) or, the modern way, a **Workflow** with a problem trigger (Module 14), which can enrich, deduplicate, open tickets and auto-remediate.
3. **Maintenance windows** suppress alerting (or detection) during planned work. Use them; deployments shouldn't page anyone.

The `trailkart` alerting profile in `15-apis-and-config-as-code/monaco/` and `terraform/` shows the same thing as code.

## Hands-on (trial, with TrailKart running)
1. Turn on payments failures: `curl -X PUT localhost:8003/chaos -H 'content-type: application/json' -d '{"failure_rate":0.4}'`. Wait for a problem (baselines need traffic history; give TrailKart a few hours of normal load first).
2. Open the problem. Which entity is root cause? Which are affected? Does the deployment event you sent show up?
3. Create a **custom alert**: static threshold on the TrailKart orders counter dropping to zero for 5 minutes. Which kind of failure does this catch that response-time alerts miss?
4. Ask Dynatrace Assist "why is checkout failing?" and compare its answer with your own reading of the problem.

## Pro tips & traps
- **Too many alerts?** Fix detection sensitivity and alerting profiles, not people's notification settings.
- **No root cause?** Usually missing topology: services not connected (broken trace propagation), OTel data without `service.name`/resource attributes, or hosts not monitored.
- Alert on **symptoms users feel** (SLOs, Module 13), investigate with causes.
- Count problems with `not(dt.davis.is_duplicate)`.

## Check yourself
<details><summary>1. Storefront, checkout and payments all slow down. How many problems should you see, and why?</summary>Ideally one: causal analysis groups the events along the call topology and names payments (or its dependency) as root cause.</details>
<details><summary>2. Baseline 200 ms, IQR 40 ms, n = 2. What's the threshold?</summary>200 + 2 × 40 = 280 ms.</details>
<details><summary>3. A metric spikes for exactly 2 minutes. With default settings, is an event raised?</summary>No: 3 of 5 minutes must violate.</details>
<details><summary>4. You want an alert when daily revenue drops 30% below normal. Built-in or custom?</summary>Custom alert on a DQL query over business events (Module 17), probably with a seasonal baseline.</details>

## Sources
- Auto-adaptive thresholds: https://docs.dynatrace.com/docs/discover-dynatrace/platform/davis-ai/anomaly-detection/concepts/auto-adaptive-threshold
- Problems Semantic Dictionary: https://docs.dynatrace.com/latest/reference/semantic-dictionary/davis.md
- Events ingest API: https://docs.dynatrace.com/docs/dynatrace-api/environment-api/events-v2/post-event
- Dynatrace Intelligence / generative AI: https://docs.dynatrace.com/docs/discover-dynatrace/platform/davis-ai
- Changelog (Anomaly Detection rename): https://docs.dynatrace.com/docs/whats-new
