# Dynatrace Mastery: from zero to pro

A hands-on curriculum for learning Dynatrace properly: the platform as it is **today** (Latest Dynatrace on Grail, December 2026), with runnable labs, tested code, and the details that trip people up in real environments and interviews.

**You'll be able to:** deploy OneAgent and the Kubernetes Operator; get OpenTelemetry, logs, metrics and business events in correctly; shape data with OpenPipeline; write DQL fluently; build dashboards, SLOs, alerting and workflows; manage configuration as code; govern access and cost; and lead an incident with Dynatrace as the source of truth.

## How it works
- **24 modules** (`00`–`23`), each with concepts, hands-on steps, pro tips, and "check yourself" questions.
- **TrailKart**, a 3-service lab app with OpenTelemetry and a chaos switch, gives you real problems to find, locally and in a free trial.
- **Tested labs**: TrailKart, an API client, an adaptive-threshold model, an SLO calculator, an instrumented AI agent and a drill runner, with tests that run offline.
- **Checked content**: every DQL block is linted, DynaKube manifests are validated against the Operator's CRD, Collector configs are validated by the real collector, and dated facts are logged in [FACT-CHECK.md](FACT-CHECK.md).

## Quick start
```bash
git clone https://github.com/Naresh1401/dynatrace-mastery.git && cd dynatrace-mastery
python3 -m venv .venv && source .venv/bin/activate      # Python 3.12
pip install -r requirements.txt
make test                                              # all offline tests and checks
cd labs/trailkart && docker compose up --build         # the lab app + OTel Collector
```
Then start with [Module 00](00-orientation/README.md). Track yourself in [PROGRESS.md](PROGRESS.md).

## Modules
| # | Module | You'll learn | Lab / artefact |
|---|---|---|---|
| 00 | [Orientation](00-orientation/README.md) · [what's changed](00-orientation/whats-changed.md) | the platform, Classic vs Latest, where to practise | – |
| 01 | [Observability foundations](01-observability-foundations/README.md) | signals, semantics, cardinality, percentiles | TrailKart tests |
| 02 | [Platform architecture](02-platform-architecture/README.md) | Grail, Smartscape, OneAgent, OpenPipeline, AppEngine | – |
| 03 | [OneAgent and ActiveGate](03-oneagent-and-activegate/README.md) | install, modes, network, updates | – |
| 04 | [Kubernetes and cloud](04-kubernetes-and-cloud/README.md) | Operator, DynaKube options, tokens | 3 validated DynaKubes |
| 05 | [DQL fundamentals](05-dql-fundamentals/README.md) · [exercises](05-dql-fundamentals/exercises.md) | fetch, filter, summarize, timeseries, parse | 25 exercises |
| 06 | [DQL advanced](06-dql-advanced/README.md) · [exercises](06-dql-advanced/exercises.md) | joins, lookup, Smartscape, DPL, performance | 15 exercises |
| 07 | [Tracing and OpenTelemetry](07-tracing-and-opentelemetry/README.md) | reading traces, OTLP rules, Collector, Live Debugger | TrailKart → trial |
| 08 | [Logs and OpenPipeline](08-logs-and-openpipeline/README.md) | ingest paths, routing, stages, buckets, masking | pipeline design |
| 09 | [Metrics, infrastructure, extensions](09-metrics-infrastructure-extensions/README.md) | metric ingest protocol, cardinality, EEC | `metric_line()` |
| 10 | [Digital experience](10-digital-experience/README.md) | RUM, Session Replay, Synthetic | – |
| 11 | [Intelligence and alerting](11-intelligence-and-alerting/README.md) | problems vs events, adaptive thresholds, alert routing | `adaptive_threshold.py` |
| 12 | [Dashboards and Notebooks](12-dashboards-and-notebooks/README.md) | dashboard design, variables, investigations | TrailKart dashboard |
| 13 | [SLOs and release validation](13-slos-and-release-validation/README.md) | error budgets, burn-rate alerts, guardians | `slo_calc.py` |
| 14 | [Workflows and AppEngine](14-workflows-and-appengine/README.md) | triggers, JS tasks, approvals, dt-app, EdgeConnect | 2 workflow scripts |
| 15 | [APIs and config as code](15-apis-and-config-as-code/README.md) | hosts, tokens, Grail query API, Monaco, Terraform | `dtapi`, Monaco, Terraform |
| 16 | [Application security](16-application-security/README.md) | RVA, RAP, posture, threat hunting | – |
| 17 | [Business observability](17-business-observability/README.md) | bizevents, revenue and funnel queries | bizevent ingest |
| 18 | [AI observability and MCP](18-ai-observability-and-mcp/README.md) | GenAI semconv, token metrics, Dynatrace MCP server | `gear_advisor.py` |
| 19 | [Administration, governance, cost](19-administration-governance-cost/README.md) | IAM, security context, segments, DPS | – |
| 20 | [Troubleshooting playbooks](20-troubleshooting-playbooks/README.md) | incident method, playbooks, blind drills | `drill.py` |
| 21 | [Capstone](21-capstone/README.md) | the whole job on one system | your portfolio |
| 22 | [Certifications](22-certifications/README.md) | the (changing) landscape, mapped to modules | study plan |
| 23 | [Interview prep](23-interview-prep/README.md) | questions with answers, scenarios | – |

Suggested pace and milestones: [ROADMAP.md](ROADMAP.md).

## Reference
- [GLOSSARY.md](GLOSSARY.md): terms, old and new names
- [cheatsheets/](cheatsheets/): [DQL](cheatsheets/dql.md), [APIs and tokens](cheatsheets/api-and-tokens.md), [OneAgent and Kubernetes](cheatsheets/oneagent-k8s.md)
- [flashcards/dynatrace.csv](flashcards/dynatrace.csv): importable into Anki (front, back, tags)
- [RESOURCES.md](RESOURCES.md): official docs, Playground, community
- [FACT-CHECK.md](FACT-CHECK.md): what was verified, how, when, and what wasn't

## Repository layout
```text
00-…23-/          modules (README + labs/exercises where relevant)
labs/trailkart/   the lab application, Collector configs, docker compose
tools/            check_dql.py, check_monaco.py, validate_dynakube.py
cheatsheets/  flashcards/
Makefile          make test (offline) · make validate (CRD download + Docker)
```

## Keeping it current
Dynatrace ships every two weeks. Facts here are dated (see FACT-CHECK.md). If you find something outdated, open an issue with the docs link that shows the change.
