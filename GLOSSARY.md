# Glossary

Old names in *italics* where they still appear in docs, tenants and conversations.

| Term | Meaning |
|---|---|
| **ActiveGate** | Proxy/routing component between OneAgents (or other sources) and Dynatrace; also runs extensions, synthetic and remote monitoring. SaaS uses **Environment** ActiveGates |
| **Alerting profile** | Filter that decides which problems reach which team/notification |
| **Anomaly Detection** (app) | Where custom alerts are defined. *Davis Anomaly Detection* until Dec 2025 |
| **AppEngine** | Runtime for custom apps and app functions inside Dynatrace (`dt-app`) |
| **AutomationEngine** | The engine behind Workflows |
| **Bizevent** | Business event: a record of a business action (order placed) with business fields |
| **Bucket** | Grail storage unit with a retention period and permissions (`default_logs`, custom buckets) |
| **Burn rate** | Speed of error-budget consumption: (100 − SLI) / (100 − target) |
| **Classic** | The previous Dynatrace product generation (entities, management zones, Dashboards Classic, classic access tokens) |
| **Collector** (OTel) | OpenTelemetry Collector; Dynatrace ships its own distribution |
| **Custom alert** | User-defined anomaly detection on a DQL query. *Anomaly detector* until Dec 2025 |
| **Delta temporality** | Metric points report the change since the last export. Required for OTLP counters/histograms in Dynatrace |
| **Discovery mode** | Lightweight OneAgent mode under the DPS Foundation & Discovery capability |
| **DPL** | Dynatrace Pattern Language, used by `parse` (matchers like `LD`, `INT`, `IPADDR`, `JSON`) |
| **DPS** | Dynatrace Platform Subscription: the consumption-based licence model |
| **DQL** | Dynatrace Query Language, the piped query language for everything in Grail |
| **dt.security_context** | Field set in OpenPipeline's Permission stage, used by IAM policy conditions for record-level access |
| **dtctl** | kubectl-style CLI for Latest Dynatrace |
| **DynaKube** | Kubernetes custom resource that tells the Dynatrace Operator what to deploy |
| **Dynatrace Assist** | The conversational AI interface (ask questions, generate DQL) |
| **Dynatrace Intelligence** | The AI layer (predictive, causal, generative, agentic). *Davis AI* until Jan 2026 |
| **EdgeConnect** | Component inside your network that lets workflows/apps reach internal systems |
| **EEC** | Extension Execution Controller: runs extensions on OneAgent or ActiveGate |
| **Error budget** | Allowed unreliability: 100% − SLO target |
| **Event** | A single anomaly or notable occurrence on an entity; problems group events |
| **Extension** | Package that collects data from a technology (SNMP, SQL, JMX, Prometheus, WMI…) |
| **Grail** | Dynatrace's data lakehouse for all observability, security and business data |
| **Guardian** (SRG) | Site Reliability Guardian: evaluates objectives to pass/warn/fail a release |
| **Hub** | Catalogue of apps, extensions and integrations |
| **IAM policy** | `ALLOW permissions WHERE conditions;` statements bound to groups |
| **Latest Dynatrace** | The current Grail- and app-based platform (sometimes "Gen3"), as opposed to Classic |
| **Live Debugger** | Non-breaking breakpoints and snapshots in running Java/Node.js code |
| **Management zone** | Classic mechanism combining filtering and access. Replaced in Latest by segments (filtering) + IAM (access) |
| **MCP server** | Dynatrace's Model Context Protocol server, letting AI agents query Dynatrace |
| **Monaco** | Dynatrace Configuration as Code CLI |
| **Notebook** | Document mixing markdown, DQL and visualisations, for analysis and investigation |
| **OneAgent** | Dynatrace's agent: auto-discovers and instruments hosts, processes and code |
| **OpenPipeline** | Ingest processing: routing, parsing, masking, security context, buckets, metric/event extraction |
| **Operator** | Dynatrace Operator for Kubernetes: deploys OneAgent/ActiveGate/injection from a DynaKube |
| **OTLP** | OpenTelemetry Protocol. Dynatrace accepts OTLP/HTTP with protobuf |
| **Platform token** | `dt0s16…` token, `Bearer` auth, permissions from its owner's IAM policies |
| **Problem** | Grouped events with a root cause and impact, from causal analysis |
| **RAP** | Runtime Application Protection: detects/blocks attacks at runtime |
| **RUM** | Real User Monitoring: user events and sessions from browsers and mobile apps |
| **RVA** | Runtime Vulnerability Analytics: vulnerabilities prioritised with runtime context |
| **Segment** | Reusable data filter for apps, dashboards and notebooks |
| **Semantic Dictionary** | Dynatrace's standard field names (e.g. `span.kind`, `loglevel`, `event.category`) |
| **Session Replay** | Visual replay of user sessions, with masking |
| **SLI / SLO** | Indicator (measured good ratio) / objective (target over a period) |
| **Smartscape** | Real-time topology model of entities and relationships; *on Grail* in Latest |
| **Span** | One operation in a trace (server, client, internal…), with timing and attributes |
| **Synthetic monitor** | Scheduled scripted check (HTTP, browser, NAM) |
| **Workflow** | Trigger + tasks automation (problems, events, schedules, on demand) |
