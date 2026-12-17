# Roadmap

About **10–12 weeks at 6–8 hours per week**. Faster if you already run observability in production; slower is fine. Each phase ends with a milestone you can show.

## Phase 1: Foundations (weeks 1–3)
| Week | Modules | Do |
|---|---|---|
| 1 | 00, 01, 02 | set up the repo, run `make test`, run TrailKart locally, read every TrailKart test |
| 2 | 05 | Playground: all 25 DQL fundamentals exercises |
| 3 | 03, 06 | 15 advanced DQL exercises; read the OneAgent docs for your OS |

**Milestone:** write any of the Module 05 queries from memory; explain Grail, Smartscape, OneAgent, OpenPipeline to a colleague in two minutes.

## Phase 2: Getting data in (weeks 4–6), start your 15-day trial here
| Week | Modules | Do |
|---|---|---|
| 4 | 07, 04 | TrailKart → trial over OTLP; kind cluster with a DynaKube |
| 5 | 08, 09 | TrailKart pipeline, bucket, metric extraction; custom metrics via `dtapi` |
| 6 | 10 | agentless RUM on a test page, an HTTP monitor |

**Milestone:** one TrailKart trace, its logs and its metrics linked in your trial; a chaos scenario found in Distributed Tracing.

> A trial lasts 15 days. If it runs out, start another for the next phase and redeploy from code (Module 15). That's good practice anyway.

## Phase 3: Turning data into answers and action (weeks 7–9)
| Week | Modules | Do |
|---|---|---|
| 7 | 11, 12 | problems from chaos; custom alert; TrailKart dashboard and an investigation Notebook |
| 8 | 13, 14 | checkout SLO with burn-rate alerts; problem → ticket workflow; release gate |
| 9 | 15 | `dtapi` against your trial; Monaco/Terraform project deployed to two environments |

**Milestone:** a bad release (chaos + deployment event) is stopped by your gate and opens a ticket automatically.

## Phase 4: Pro (weeks 10–12)
| Week | Modules | Do |
|---|---|---|
| 10 | 16, 17, 18 | vulnerability walkthrough; revenue chart; instrumented AI agent; MCP with a read-only token |
| 11 | 19, 20 | IAM with security context; segments; cost checklist; three blind drills |
| 12 | 21, 22, 23 | capstone; certification plan; mock interview with Module 23 |

**Milestone:** the capstone repository and three written postmortems.

## Keep going
- Re-run the drills monthly until you consistently find root cause in under 15 minutes.
- Follow the Dynatrace changelog; update your notes (and FACT-CHECK.md) when something changes.
- Contribute: answer questions on the Dynatrace Community.
