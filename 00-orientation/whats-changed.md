# What changed: Classic → Latest Dynatrace (name map, checked Dec 2026)

Use this page whenever a tutorial, colleague or old runbook says something that doesn't match your screen.
Every row is backed by a source in [FACT-CHECK.md](../FACT-CHECK.md).

| You may read... | Today it is... | Notes |
|---|---|---|
| **Davis AI** | **Dynatrace Intelligence** | Renamed at Perform, 28 Jan 2026. Covers predictive, causal, generative and agentic AI. "Davis" survives in data names (`dt.davis.problems`, `dt.davis.events`) and some UI text. |
| **Davis CoPilot** | **Dynatrace Assist** (the conversational interface) plus generative-AI skills: natural language → DQL, "Explain query", troubleshooting-guide suggestions | The Dashboards docs still mention "Davis CoPilot" in places. |
| **Davis anomaly detector** | **Custom alert** (in the **Anomaly Detection** app) | Renamed 5 Dec 2025. |
| **Management zones** (for filtering) | **Segments** | "Segments replace the data filtering role of management zones." Access control moves to **IAM policies**. |
| **Classic access tokens** (`Api-Token`) | **Platform tokens** (`Bearer`) and **OAuth clients** for platform APIs | Classic tokens still work for the Environment API v2 (`/api/v2/...`). Platform tokens exist only in Latest Dynatrace. |
| OTLP scopes `openTelemetryTrace.ingest`, `metrics.ingest`, `logs.ingest` | Platform-token scopes `openpipeline:traces:ingest`, `openpipeline:metrics:ingest`, `openpipeline:logs:ingest` | Both work; docs now lead with platform tokens. |
| Log processing rules, metric extraction rules (Classic settings) | **OpenPipeline** | One processing layer for logs, events, bizevents, spans, metrics, user events. The Classic pipeline is not available to accounts created from September 2026. |
| Metric selectors (`builtin:service.response.time:splitBy()`) | **DQL** `timeseries` | Metric selectors still exist in Classic APIs and some Terraform resources. |
| Entity selectors, `dt.entity.host` fields on records | **Smartscape on Grail**: `smartscapeNodes`, `traverse`, `dt.smartscape.host` | `dt.entity.*` fields are marked *deprecated* in the Semantic Dictionary. You'll still see them in many tenants, docs and queries. |
| `request.is_failed`, `request.is_root_span` (spans) | `transaction.is_failed`, `transaction.is_root_span` with `transaction.is_endpoint_request` | The new fields are marked experimental. |
| `affected_entity_ids`, `root_cause_entity_id` (problems) | `smartscape.affected_entities`, `root_cause.smartscape_entity` | Old names are deprecated. |
| Data Explorer, Classic dashboards | **Notebooks** and **Dashboards** apps (DQL-based) | |
| PurePath view | **Distributed Tracing** app | PurePath is still the name of OneAgent's trace technology. |
| `classicFullStack` DynaKube | `cloudNativeFullStack` | `classicFullStack` deprecated (Nov 2026). |
| DynaKube `v1beta1`–`v1beta4` | `v1beta6` (also `v1beta5`) | Operator v1.11.1 serves only v1beta5 and v1beta6. |
| OpenLLMetry (Traceloop) for LLM tracing | **OpenInference**, or OpenTelemetry with GenAI semantic conventions | OpenLLMetry support ends 31 Jan 2027. |
| Master certification | retired; the **Ambassador** recognition replaced it | Specialist certifications were decommissioned. See Module 22. |

## The two-host rule (a classic trap)

| Host | Used for |
|---|---|
| `https://<env-id>.apps.dynatrace.com` | the UI, **Platform APIs** (`/platform/...`), Monaco/dtctl environment URL, MCP server |
| `https://<env-id>.live.dynatrace.com` | **Environment API v2** (`/api/v2/...`), **OTLP** (`/api/v2/otlp`), DynaKube `apiUrl` (`.../api`) |

Copying the URL from your browser gives you `.apps.`. For OTLP and `/api/v2` you must change it to `.live.`, or you'll get HTTP 404.
