# Fact-check ledger

**Checked:** December 2026, against docs.dynatrace.com (including the `latest/...md` pages), Dynatrace GitHub repositories and releases, npm/PyPI package metadata, and by running the tools named below.
Dynatrace ships every two weeks. Treat anything here as true *as of this date*, and re-check before relying on it in production or an exam.

## How things were verified
| Method | Used for |
|---|---|
| **Ran it** | TrailKart tests and docker compose stack; Collector configs with the real collector's `validate`; DynaKube manifests against the Operator v1.11.1 CRD; all lab tests; DQL linter; Monaco structure checker; `node --check` |
| **Read the docs page** | product behaviour, limits, names, API contracts (sources listed per row) |
| **Read the package/source** | `@dynatrace-sdk/client-query` 1.29.0 typings (Grail query API); `opentelemetry-semantic-conventions` 0.67b1 constants (GenAI names); Monaco and Terraform provider repositories |
| **Community sources only** | certifications (flagged as such in Module 22) |

## What was NOT verified (read this)
- **No live Dynatrace environment was used.** The trial hands-on steps (sending TrailKart data, OpenPipeline, workflows, SLOs, dashboards, IAM) are written from the documentation and have not been executed end to end. The *local* parts (TrailKart, Collector, tests) were run.
- **Monaco**: the project was checked structurally (`tools/check_monaco.py`: manifest shape, config types, template rendering, JSON validity, Jinja escaping) but **not** with `monaco deploy --dry-run`.
- **Terraform**: `main.tf` attributes were cross-checked against the provider's resource documentation, but **not** run through `terraform init/validate/plan`.
- **DQL**: every ```dql block passes `tools/check_dql.py` (known commands and functions, balanced brackets and quotes), which is a lint, **not** execution against Grail. Field names come from the Semantic Dictionary; tenants vary (see the `dt.entity.*` → `dt.smartscape.*` note).
- **Workflow scripts** pass `node --check` (syntax) but weren't executed in the Dynatrace JavaScript runtime.
- **Hedged or omitted** because they couldn't be confirmed: Dashboards Classic end-of-life date; the exact status wording of management zones; Synthetic monitor sub-types and how private locations are deployed; Kubernetes Classic app status; a Data Explorer app; a JSON example body for log ingest (the API page has none); DQL `arrayMax`; the `@` time-alignment syntax in DQL; a DPL `TIMESTAMP` matcher; whether IAM policies are scoped per account vs per environment; certification exam details (question counts, scores, prices).

## Verified facts by area

### Naming and AI
| Fact | Source |
|---|---|
| Davis AI renamed **Dynatrace Intelligence** (Perform, 28 Jan 2026): predictive, causal, generative and agentic AI | Dynatrace press release / docs `latest/intelligence` |
| **Dynatrace Assist** is the conversational interface; "Davis CoPilot" still appears in the Dashboards docs | `latest/intelligence/agentic-and-generative-ai-overview.md` |
| 2025-12-05: "Davis Anomaly Detection" → "Anomaly Detection"; "anomaly detector" → "custom alert" | docs changelog |
| GenAI limits: 25 questions per user and 60 per environment per rolling 15 minutes | generative AI docs |
| MCP server endpoint `…apps.dynatrace.com/platform-reserved/mcp-gateway/v0.1/servers/dynatrace-mcp/mcp`; Bearer auth, platform token recommended; `mcp-gateway:servers:invoke` + `:read`; Run query ≤ 1,000 records; List problems = 200 most recent; tool list as in Module 18 | `latest/intelligence/dynatrace-mcp.md` |

### Access, tokens, APIs
| Fact | Source |
|---|---|
| Classic token header `Api-Token`; platform tokens `Bearer`, prefix `dt0s16`, only for platform services and ingest; "can still use existing Classic access tokens in Latest Dynatrace, but can't create new ones there" | `latest/administer/tokens-and-oauth-clients.md` |
| OAuth client credentials at `sso.dynatrace.com/sso/oauth2/token`, `resource=urn:dtaccount:<uuid>`, space-separated scopes, `expires_in` 300 | OAuth docs |
| Grail query: `query:execute` / `query:poll`, states NOT_STARTED/RUNNING/SUCCEEDED/RESULT_GONE/CANCELLED/FAILED; `requestToken` only from execute; results kept ~1 minute; bucket + table permissions | `latest/reference/storage/platform-storage-query-v1.md`; `@dynatrace-sdk/client-query` 1.29.0 |
| Problems API v2: pageSize default 50, max 500; with `nextPageKey` send only `fields` besides it | API reference |
| Events ingest: eventType enum (11 values), ≤ 100 properties, timeout default 15 min, max 360 | `latest/reference/api-environment-v2/events/events-ingest-post` |
| Metric line protocol examples (verbatim), key 3–255 chars, ≤ 50 dimensions, timestamps −1 h / +10 min; ingest API 202 ok, 400 = some lines invalid (valid accepted; `linesOk`, `linesInvalid`, `invalidLines`) | metric ingestion protocol page; `metrics-ingest-post.md` |
| Log ingest: content types; `X-Dynatrace-Attr`, `X-Dynatrace-Options` (`structure`, SaaS only); 204 / 200 partial / 400 / 413; 429/502/503/504 retry with backoff | `latest/reference/api-environment-v2/logs/logs-ingest-post.md` |
| Bizevents ingest: JSON / CloudEvents content types, 5 MB, −24 h / +10 min, `source`→`event.provider`, `type`→`event.type`, `openpipeline:bizevents:ingest` or `bizevents.ingest` | `latest/reference/api-environment-v2/business-events/bizevents-ingest-post.md` |

### OpenTelemetry
| Fact | Source |
|---|---|
| OTLP at `…live.dynatrace.com/api/v2/otlp` + `/v1/traces`, `/v1/metrics`, `/v1/logs`; HTTP/protobuf only; platform scopes `openpipeline:{traces,metrics,logs}:ingest` | OTLP export docs |
| Delta temporality required for counters/histograms; summaries unsupported; 4 MB and 15,000 data points per request; 50 dimensions (100 with advanced OTLP dimensions); 100,000 metric keys per environment; `dt.` prefix reserved and dropped | `latest/ingest/opentelemetry/otlp-api/about-metrics-ingest` |
| Dynatrace Collector: each minor supported three months; contrib "only for testing purposes"; v0.63.0 bundles upstream 0.167.0; exporter named `otlp_http` | `latest/ingest/opentelemetry/collector.md`; GitHub releases; **ran** `validate` |
| Python FastAPI/httpx instrumentations emit old HTTP names unless `OTEL_SEMCONV_STABILITY_OPT_IN=http` | **ran** (tests failed without it) |
| GenAI semconv names (`gen_ai.provider.name`, `gen_ai.system` deprecated, `gen_ai.client.token.usage`…) | `opentelemetry-semantic-conventions` 0.67b1, checked by tests |
| OpenInference recommended; OpenLLMetry end of support 31 Jan 2027; evaluations moving to Arize AX | `latest/observe/ai-observability-for-generative-ai.md` |
| Live Debugger: Java and Node.js; IDE plugins; ActiveGate `debugging` capability on Kubernetes; billed via Code Monitoring (container-hours) | `latest/observe/live-debugger.md` |

### Kubernetes
| Fact | Source |
|---|---|
| Operator v1.11.1; CRD serves DynaKube `v1beta5` and `v1beta6` (storage); `classicFullStack` deprecated | Operator release + CRD; **ran** `validate_dynakube.py` |
| Samples on the Operator's `main` branch use a `selfMonitoring` field the v1.11.1 CRD lacks; samples at tag v1.11.1 validate | **ran** |
| Helm chart `oci://public.ecr.aws/dynatrace/dynatrace-operator`; Helm 4 uses `--rollback-on-failure` instead of `--atomic` | Operator install docs |
| Token permissions for operator and data ingest | `latest/ingest/setup-on-k8s/deployment/tokens-permissions.md` |

### Data, OpenPipeline, governance
| Fact | Source |
|---|---|
| Built-in bucket retentions (incl. `default_securityevents_builtin` 3 y, `dt_system_events` 1 y); custom 1 day–10 years plus a week; 250 custom buckets; naming rules; names immutable | `latest/operate/setup.md` |
| OpenPipeline scopes, 10 fixed stages in order, routing rules, Classic pipeline not for accounts created from Sep 2026 | OpenPipeline docs |
| IAM `ALLOW … WHERE …;`, max 100 statements per policy; policies bound to groups | `iam-policystatement-syntax.md`, `working-with-policies.md` |
| Segments replace management zones for filtering | segments docs |

### Detection, SLOs, automation
| Fact | Source |
|---|---|
| Auto-adaptive threshold: 7 days per-minute reference, p99 baseline, IQR fluctuation, daily per entity, 3-of-5 sliding window (≤ 60 min) | auto-adaptive threshold docs; modelled in `adaptive_threshold.py` |
| SLOs are DQL-based; burn rate (100 − SLI) / (100 − target); Site Reliability Guardian GA | SLO and SRG docs |
| Workflow triggers; default actions; Run JavaScript 120 s / 256 MB / 6 MB; allowlist at Settings > General > External requests; simple workflows = one task, no JS, no workflow hours | `latest/operate/default-workflow-actions/run-javascript-workflow-action.md`, `workflows-concepts.md` |
| Jinja `{{ event()[...] }}`, `{{ result("task") }}` | `latest/operate/workflows-reference.md` |
| Dashboard tiles: Query, Explore, Code, Markdown; variables `$key` | dashboards docs |

### Experience, security, extensions
| Fact | Source |
|---|---|
| RUM in `user.events` / `user.sessions`; RUM JS ≥ 1.329; automatic vs agentless injection | RUM docs |
| Session Replay: preview label removed 27 Jul 2026; unmasked playback needs `session-replay:sessions:replay-without-masking`; unsupported on Cordova, React Native, Flutter, Xamarin, .NET MAUI | `latest/observe/session-replay.md`, RUM permissions page |
| Synthetic monitor types HTTP, browser, NAM; Synthetic for Workflows | `latest/observe/synthetic.md` |
| EEC runs local on OneAgent, remote on ActiveGate; SQL extensions on Kubernetes via the Operator; SNMP, WMI, Prometheus, SQL, JMX | `latest/ingest/extensions.md` |
| SPM: CIS on by default for Kubernetes; DORA, NIST, DISA STIG optional | security posture docs |

### Tooling versions (December 2026)
| Tool | Version |
|---|---|
| Monaco CLI | 2.32.0 (OpenPipeline support removed Oct 2026; platform token auth needs 2.24.0+) |
| Terraform provider `dynatrace-oss/dynatrace` | 1.109.0 |
| Dynatrace Operator | 1.11.1 |
| Dynatrace OTel Collector | 0.63.0 |
| `dt-app` | requires Node.js 24 |
| Python lab stack | see `labs/trailkart/requirements.txt` and `requirements.txt` |

## Corrections log
| Date | What changed |
|---|---|
| 2026-12 | `metric_line()` writes simple dimension values unquoted, to match the protocol reference examples exactly |
| 2026-12 | Grail query client keeps the `requestToken` from execute (poll responses don't carry it) |
| 2026-12 | Removed an `arrayMax` example from Module 06 (couldn't confirm the function) |
| 2026-12 | Synthetic private locations wording hedged; Session Replay permission named exactly |
| 2026-12 | Six documentation links that had moved were updated using the docs' own `llms.txt` index |
