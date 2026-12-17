# Module 09: Metrics, infrastructure and extensions

> **Goal:** monitor hosts, processes and networks; ingest your own metrics correctly; and bring in technologies OneAgent can't see with Extensions.

## 1. Infrastructure observability
- **Infrastructure & Operations** app: hosts, processes and containers, with CPU, memory, disk, network and availability.
- **Kubernetes** app: clusters and workloads (Module 04). **Clouds** app: AWS, Azure, Google Cloud.
- OneAgent's host metrics are in Grail as metrics such as `dt.host.cpu.usage`. Query with `timeseries`.
- Dynatrace baselines these automatically and raises **resource contention** problems (e.g. CPU saturation, low disk) and **availability** problems (host or process unavailable).

```dql
timeseries cpu = avg(dt.host.cpu.usage), by: { dt.entity.host }, from: -6h
| fieldsAdd avg_cpu = arrayAvg(cpu)
| filter avg_cpu > 80
```

## 2. Metric types and where they come from
| Type | Example | Notes |
|---|---|---|
| **Gauge** | queue depth, temperature | a value at a point in time |
| **Counter** | orders placed, errors | must be **delta** when sent via OTLP |
| **Histogram** | request duration buckets | enables percentiles; delta via OTLP |

Sources: OneAgent (built-in), OTLP (Module 07), the **metric ingest API** (line protocol, below), **extensions**, **OpenPipeline metric extraction** from logs/spans/events (Module 08), cloud integrations.

## 3. Metric ingest protocol (line protocol)
`POST https://<env-id>.live.dynatrace.com/api/v2/metrics/ingest`, scope `metrics.ingest`, body = lines of:
```text
metric.key,dimension=value payload [timestamp_ms]
```
Examples from the protocol reference:
```text
mymetric,team=teamA,businessapp=hr 1000 1609459200000
cpu.temperature,hostname=hostA,cpu=1 gauge,min=17.1,max=17.3,sum=34.4,count=2
new_user_count,region=EAST count,delta=50
```
- A plain number is a gauge; `gauge,min=,max=,sum=,count=` is a pre-aggregated gauge (all four required); `count,delta=` is a counter.
- Keys: 3–255 chars, dot-separated, letters, digits, `-`, `_`. Up to 50 dimensions. Timestamp in UTC ms, from 1 h in the past to 10 min in the future (omit it to use server time).
- `202` = accepted; `400` = some lines invalid (the valid ones are still accepted: read `linesInvalid`).
- Build lines safely with `metric_line()` in `15-apis-and-config-as-code/dtapi/client.py` (tested against these exact examples).

## 4. Cardinality and cost
Every unique dimension combination is a series. Rules:
- Dimensions are for **low-cardinality grouping** (region, tier, service), never IDs.
- Prefer extracting a metric in OpenPipeline over keeping and scanning raw logs for dashboards.
- Total active metric keys per environment are limited (100,000 for OTLP metrics), and series counts drive cost.

## 5. Extensions
- An extension is "a package that defines how Dynatrace collects metrics, events, and logs from an external technology": network devices, databases, message brokers, anything with an API.
- Managed in the **Extensions** app; installed from the **Hub** or built yourself.
- Run by the **Extension Execution Controller (EEC)**: on a **OneAgent** for local data sources, on an **ActiveGate** (group) for remote ones, and SQL extensions can also run on Kubernetes via the Dynatrace Operator.
- Data sources include **SNMP, WMI, Prometheus, SQL** (Oracle, SQL Server, PostgreSQL, MySQL, SAP HANA, IBM, Snowflake) and **JMX**.
- Design question you'll get asked: *OneAgent, extension, or OTel Collector receiver?* OneAgent if it runs on the host and is supported; an extension for packaged device/DB monitoring with Dynatrace topology and dashboards; the Collector when the team already standardised on OTel receivers.

## Hands-on
1. Send custom metrics with the tested client:
```python
from dtapi import EnvironmentApi, metric_line
api = EnvironmentApi("https://<env-id>.live.dynatrace.com", "<token with metrics.ingest>")
api.ingest_metrics([
    metric_line("trailkart.warehouse.queue_depth", 42, dimensions={"warehouse": "north"}),
    metric_line("trailkart.returns", delta=3, dimensions={"reason": "wrong_size"}),
])
```
2. Chart them:
```dql
timeseries depth = avg(trailkart.warehouse.queue_depth), by: { warehouse }, from: -1h
```
3. In the Hub, open the extension for a database you use. Note: data source, where it runs (OneAgent vs ActiveGate), what it adds to Smartscape.

## Check yourself
<details><summary>1. Write the line to record that 5 orders were placed in region "eu".</summary>`trailkart.orders,region=eu count,delta=5`</details>
<details><summary>2. Your batch of 1,000 metric lines returns 400. Is all data lost?</summary>No. 400 means some lines were invalid; valid lines are still accepted. Check `linesInvalid` and the error details.</details>
<details><summary>3. You need to monitor 300 network switches. OneAgent?</summary>No: you can't install it on switches. Use an SNMP extension running on an ActiveGate group.</details>

## Sources
- Metric ingestion protocol: https://docs.dynatrace.com/docs/extend-dynatrace/extend-metrics/reference/metric-ingestion-protocol
- Metrics ingest API: https://docs.dynatrace.com/latest/reference/api-environment-v2/metrics/metrics-ingest-post.md
- Extensions: https://docs.dynatrace.com/latest/ingest/extensions.md
