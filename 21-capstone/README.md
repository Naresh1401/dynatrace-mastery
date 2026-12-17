# Module 21: Capstone, observability for TrailKart, end to end

> **Goal:** do the whole job a Dynatrace lead does, on one system, and leave behind something you can show in an interview.

## The brief
TrailKart is going to production on Kubernetes. Leadership wants:
1. Every service, dependency and user journey observable.
2. Teams paged only for things users feel, with a root cause.
3. Releases blocked automatically if they hurt reliability.
4. Business impact (orders, revenue) visible during incidents.
5. Least-privilege access and predictable cost.
6. Everything reproducible from Git.

## Deliverables
| # | Deliverable | Built in module |
|---|---|---|
| 1 | Kubernetes cluster with DynaKube (application observability or full-stack), TrailKart deployed and auto-instrumented, *or* instrumented with OTel through the Collector. Explain your choice | 03, 04, 07 |
| 2 | OpenPipeline: TrailKart route and pipeline, DEBUG dropped, a masking rule, an error-count metric extracted, `dt.security_context` set, logs to a 90-day bucket | 08, 19 |
| 3 | Business events for orders (placed, declined) and a revenue chart | 17 |
| 4 | Two SLOs (checkout availability, storefront p95 latency) with fast/slow burn-rate alerts | 13 |
| 5 | Alerting profile for the TrailKart team; problem → ticket workflow (idempotent) | 11, 14 |
| 6 | Release gate: a guardian or `deployment-gate.js`, called from a CI pipeline after deploy | 13, 14 |
| 7 | TrailKart overview dashboard (≤ 12 tiles, with a `service` variable) and a runbook Notebook | 12 |
| 8 | IAM: a `trailkart` group with read-only, security-context-scoped access; a segment | 19 |
| 9 | All configuration that the tools support as code (Monaco or Terraform), deployable to a second environment | 15 |
| 10 | Three blind drills (`drill.py`) investigated and written up as postmortems | 20 |
| 11 | A one-page **cost estimate**: ingest/retention per data type and the levers you'd pull | 19 |
| 12 | A 10-minute walkthrough (recorded or written) explaining architecture and decisions | – |

## Rubric
| Area | Excellent looks like |
|---|---|
| Coverage | every hop of a checkout trace is connected; RUM or Synthetic covers the user journey |
| Signal quality | alerts map to user impact; every alert has an owner and a runbook |
| Automation | a bad release is stopped without a human; tickets aren't duplicated |
| Governance | a second team could be onboarded by copying a folder; no one has more access than needed |
| Reproducibility | a new environment is configured from Git in minutes |
| Communication | decisions and trade-offs are written down (why OTel or OneAgent here, why these retentions) |

## Suggested repository layout for your capstone
```text
trailkart-observability/
├── k8s/                 # DynaKube, TrailKart manifests
├── monaco/              # or terraform/
├── workflows/scripts/   # JS tasks
├── slo/                 # SLO definitions + burn-rate settings
├── dashboards/
├── postmortems/         # drill write-ups
├── docs/decisions.md    # architecture decision records
└── docs/cost.md
```

## Stretch goals
- Add the gear advisor (Module 18) as a TrailKart feature and track its token cost per order.
- Auto-remediation with an approval step: when payments fails, flip checkout to a "pay later" mode.
- Query your environment from an MCP-capable agent with a read-only service user, and document the guardrails.
