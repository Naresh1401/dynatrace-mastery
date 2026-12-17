# Module 13: SLOs, error budgets and release validation

> **Goal:** define reliability in terms users care about, alert on how fast you're burning the budget, and stop bad releases automatically.

## 1. The vocabulary
| Term | Meaning | TrailKart example |
|---|---|---|
| **SLI** | a measured ratio of good events | % of checkout requests that succeed |
| **SLO** | target for the SLI over a period | 99.5% over 28 days |
| **Error budget** | the allowed failures: 100 − target | 0.5% of requests ≈ 3.4 hours of full outage in 28 days |
| **Burn rate** | how fast you spend budget, relative to "exactly on target" | 1× = budget ends exactly at period end; 14.4× = gone in ~2 days |

Burn rate = (100 − SLI in the window) / (100 − target). An SLI of 92.5% against a 99.5% target is (7.5 / 0.5) = 15× burn.

## 2. SLOs in Dynatrace
- The **Service-Level Objectives** app defines SLOs with **DQL**: the SLI query, target, warning level and evaluation timeframe. Templates cover common cases (service availability, performance, Kubernetes).
- SLOs live alongside everything else: put them on dashboards, alert on them, use them as release gates, manage them as code (`slo-v2` type in Monaco, Module 15).
- SLI from spans, success ratio of checkout server spans:
```dql
fetch spans, from: -1h
| filter service.name == "checkout" and span.kind == "server"
| summarize total = count(), failed = countIf(span.status_code == "error")
| fieldsAdd sli = 100.0 * (total - failed) / total
```
- SLI over time (what an SLO chart plots):
```dql
fetch spans, from: -24h
| filter service.name == "checkout" and span.kind == "server"
| makeTimeseries total = count(), failed = countIf(span.status_code == "error"), interval: 1h
| fieldsAdd sli = 100.0 * (total[] - failed[]) / total[]
```

## 3. Alerting on burn rate, not on the SLO
Alerting when the SLO is already breached is too late; alerting on every blip is noise. Use **multi-window burn-rate alerts** (Google SRE Workbook):

| Rule | Long window | Short window | Burn rate | Action | Budget spent when it fires |
|---|---|---|---|---|---|
| fast burn | 1 h | 5 min | 14.4× | page | 2% in 1 h |
| medium burn | 6 h | 30 min | 6× | page | 5% in 6 h |
| slow burn | 3 d | 6 h | 1× | ticket | 10% in 3 d |

Both windows must exceed the rate: the long one proves it's significant, the short one proves it's still happening (so the alert clears quickly after the fix). In Dynatrace, build these as **custom alerts** on the SLO's burn rate (e.g. a 1 h look-back with a threshold in the 10–14 range for the fast burn).

**Lab:** [`labs/slo_calc.py`](labs/slo_calc.py) implements SLI, error budget, burn rate, time-to-exhaustion and the three rules:
```bash
cd 13-slos-and-release-validation/labs
python slo_calc.py        # a worked checkout scenario: which rules fire?
python -m pytest -q       # 7 tests
```

## 4. Release validation: Site Reliability Guardian
- **Site Reliability Guardian (SRG)** evaluates a set of **objectives** (DQL queries or SLOs, each with pass/warning thresholds) for a timeframe and returns **pass / warning / fail**.
- Typical use: after deploying to staging or a canary, a CI pipeline (or a workflow triggered by an SDLC/deployment event) runs the guardian; on *fail*, stop the rollout or roll back.
- Objectives to start with: error rate, p95 latency, throughput not collapsing, no new error log patterns, no new vulnerabilities (Module 16).
- For a single check, a plain workflow task is enough: see `14-workflows-and-appengine/scripts/deployment-gate.js`, which fails if checkout's error rate over 15 minutes exceeds 1%.

```mermaid
flowchart LR
  CI[CI/CD deploys v2 to staging] --> EV[Deployment event to Dynatrace]
  EV --> WF[Workflow]
  WF --> SRG[Site Reliability Guardian<br/>objectives: errors, p95, throughput]
  SRG -->|pass| PROMOTE[Promote to prod]
  SRG -->|fail| STOP[Stop / roll back + notify]
```

## Hands-on
1. Create a TrailKart **checkout availability** SLO (99.5%, 7 days for faster feedback) from the SLI query above.
2. Run `slo_calc.py` with your own numbers: what SLI over the last hour makes the fast-burn rule fire for a 99.9% target? (Answer: 14.4 × 0.1 = 1.44% errors → SLI ≤ 98.56%.)
3. Create a guardian with two objectives (error rate < 1%, p95 < 800 ms). Turn on payments latency chaos and run it. Then turn chaos off and run it again.

## Pro tips & traps
- **Start with 2–3 SLOs per critical user journey**, not one per microservice.
- Targets come from users and the business, not from current performance. "100%" is never the right target.
- An SLO without an agreed **error budget policy** ("when budget is gone, we freeze features") is just a chart.
- Exclude what you can't control or doesn't matter (health checks, bots) in the SLI query, and write down why.

## Check yourself
<details><summary>1. Target 99.9% over 30 days. How many minutes of total outage is the budget?</summary>0.1% × 30 × 24 × 60 = 43.2 minutes.</details>
<details><summary>2. Last hour SLI 98%, target 99.5%. Burn rate?</summary>(100 − 98) / (100 − 99.5) = 4×.</details>
<details><summary>3. Why two windows per burn-rate rule?</summary>Long window: the burn is significant, not a blip. Short window: it's still happening, so the alert resets soon after recovery.</details>
<details><summary>4. What's the difference between an SLO and a guardian?</summary>An SLO tracks reliability continuously over a period; a guardian is a point-in-time evaluation of objectives, typically to approve or block a release.</details>

## Sources
- Service-Level Objectives: https://docs.dynatrace.com/docs/deliver/service-level-objectives
- Site Reliability Guardian: https://docs.dynatrace.com/docs/deliver/site-reliability-guardian
- SRE Workbook, alerting on SLOs: https://sre.google/workbook/alerting-on-slos/
