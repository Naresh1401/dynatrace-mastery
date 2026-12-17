# Module 02: Platform architecture

> **Goal:** draw Dynatrace's architecture from memory and explain what each part does, so every later module has a place to hang.

## Why it matters
Interviewers and architects ask "how does data get from my app into that dashboard?" Pros answer with the components below, in order.

## 1. The big picture

```mermaid
flowchart LR
  subgraph Sources
    OA[OneAgent<br/>hosts, processes, code]
    OT[OpenTelemetry<br/>SDKs / Collector]
    K8[Kubernetes Operator]
    API[APIs: logs, events,<br/>metrics, bizevents]
    RUM[RUM JavaScript /<br/>mobile agents]
    SYN[Synthetic monitors]
    EXT[Extensions<br/>SNMP, SQL, JMX, Prometheus...]
  end
  AG[ActiveGate<br/>routing, cloud APIs,<br/>extensions, synthetic]
  OP[OpenPipeline<br/>route, parse, enrich, mask,<br/>extract metrics, assign bucket]
  G[(Grail<br/>data lakehouse<br/>+ DQL)]
  SS[Smartscape<br/>dependency graph]
  DI[Dynatrace Intelligence<br/>anomaly detection, root cause,<br/>generative & agentic AI]
  AE[AutomationEngine<br/>Workflows]
  APPS[AppEngine apps<br/>Notebooks, Dashboards, Problems,<br/>Services, Logs, ... + your own]
  OA --> AG
  OA --> OP
  OT --> OP
  K8 --> OA
  API --> OP
  RUM --> OP
  SYN --> OP
  EXT --> AG
  AG --> OP
  OP --> G
  G <--> SS
  G --> DI
  SS --> DI
  DI --> AE
  G --> APPS
  DI --> APPS
  AE --> APPS
```

## 2. The components

| Component | What it does | Module |
|---|---|---|
| **OneAgent** | one installer per host; auto-discovers processes and injects code modules into Java, .NET, Node.js, Go, PHP, Python...; collects host metrics, logs, traces | 03 |
| **ActiveGate** | a proxy/worker you run: routes OneAgent traffic, polls cloud and remote APIs, runs extensions remotely, runs private synthetic monitors | 03 |
| **Dynatrace Operator** | deploys and manages OneAgent and ActiveGate on Kubernetes via the `DynaKube` custom resource | 04 |
| **OpenPipeline** | the ingest processing layer: routing, parsing, enrichment, masking, dropping, metric/event extraction, bucket assignment, security context, cost allocation | 08 |
| **Grail** | schema-on-read data lakehouse for all signals; data lives in **buckets** with a retention period; queried with **DQL** | 05, 06, 19 |
| **Smartscape** | the real-time topology graph: hosts → processes → services → applications, plus Kubernetes and cloud objects | 02, 06 |
| **Dynatrace Intelligence** | baselining and anomaly detection, causal root-cause analysis, forecasting, generative AI (Dynatrace Assist, NL→DQL), agentic AI, MCP server | 11, 18 |
| **AutomationEngine** | runs **Workflows**: triggers (problems, events, schedules), tasks (JavaScript, DQL, HTTP, integrations) | 14 |
| **AppEngine** | runtime for apps, both Dynatrace's own (Notebooks, Dashboards...) and yours (`dt-app`) | 14 |
| **Hub** | catalogue of apps, extensions and integrations to install | 09 |

## 3. Deployment models
- **SaaS** (most common): Dynatrace runs the cluster; you get an environment `https://<env-id>.apps.dynatrace.com`.
- **Managed**: you run the cluster in your data centre. Many Latest-Dynatrace features (Grail, apps, dtctl) are SaaS-only; check before promising them.
- An **account** holds one or more **environments** (tenants). Users, groups, policies and licensing are managed at **account** level (`myaccount.dynatrace.com`).

## 4. Smartscape: why Dynatrace knows *what's connected*
OneAgent sees process-to-process communication on each host and stitches it into a graph:
- **vertical**: service → process → host → (VM / node) → (cloud / cluster)
- **horizontal**: service → service calls (from traces)

This graph is what makes **causal** root-cause analysis possible: when the checkout service slows down and its host's disk is full, Dynatrace can say *the disk caused it* instead of firing two unrelated alerts. In Latest Dynatrace, topology is queryable in DQL with `smartscapeNodes`, `smartscapeEdges` and `traverse` (Module 06).

## 5. Entities and IDs
Everything Dynatrace models is an *entity* with an ID such as `HOST-…`, `PROCESS_GROUP_INSTANCE-…`, `SERVICE-…`. You'll meet them as:
- Classic: `dt.entity.host`, `dt.entity.service` fields and `fetch dt.entity.service`
- Latest: Smartscape node IDs and `dt.smartscape.*` fields (the Semantic Dictionary marks the `dt.entity.*` record fields as deprecated)

Both appear in real tenants today. Learn to read both.

## 6. Licensing model in one minute (DPS)
The **Dynatrace Platform Subscription (DPS)** is a commitment you consume through **capabilities**: e.g. Full-Stack Monitoring (GiB-hours of host memory), Infrastructure Monitoring, Foundation & Discovery, log ingest/retain/query, Code Monitoring (Live Debugger)… Usage is recorded as billing usage events in Grail, so you can query your own costs with DQL (Module 19).

## Hands-on (Playground)
1. Open the Playground and find, without searching the web: **Services**, **Distributed Tracing**, **Problems**, **Logs**, **Notebooks**, **Dashboards**, **Kubernetes**, **Infrastructure & Operations**, **Workflows**, **Hub**.
2. Open any problem. Find the **root cause** entity and follow it to its host.
3. Open a Notebook and run:
```dql
fetch logs
| summarize records = count(), by: { loglevel }
| sort records desc
```
4. Then:
```dql
smartscapeNodes HOST
| limit 10
```

## Pro tips & traps
- Keep the two hosts straight: **`.apps.`** for UI and platform APIs, **`.live.`** for `/api/v2` and OTLP.
- "It's in Grail" doesn't mean "it's free to query": queries scan data and consume DPS. Filter early and narrow the timeframe (Module 06).
- Don't promise SaaS-only features to a Managed customer.

## Check yourself
<details><summary>1. Name, in order, the components data passes through from a Java app to a dashboard tile.</summary>OneAgent (code module) → optionally ActiveGate → OpenPipeline → Grail (bucket) → DQL query in the Dashboards app.</details>
<details><summary>2. What makes Dynatrace root-cause analysis "causal" rather than correlation?</summary>It uses the Smartscape topology (who calls whom, what runs where) to follow cause → effect, not just "these alerts happened at the same time".</details>
<details><summary>3. Where are users, groups and policies managed?</summary>At account level (Account Management, myaccount.dynatrace.com), not per environment.</details>

## Sources
- What is Dynatrace (platform): https://docs.dynatrace.com/docs/discover-dynatrace/platform
- Smartscape DQL commands: https://docs.dynatrace.com/latest/reference/dynatrace-query-language/commands/smartscape-commands.md
- DPS key concepts: https://docs.dynatrace.com/docs/manage/subscriptions-and-licensing/dynatrace-platform-subscription
