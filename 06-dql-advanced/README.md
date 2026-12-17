# Module 06: DQL advanced

> **Goal:** correlate data across sources, parse anything, query topology and problems, and write queries that are fast and cheap.

## 1. Correlation: `lookup`, `join`, `append`, `joinNested`

| Command | Use when | Notes |
|---|---|---|
| `lookup` | enrich each record with fields from a small table | keeps only the **top match**; new fields are prefixed `lookup.` unless you set `fields:` |
| `join` | SQL-style join, `kind: inner` (default), `leftOuter`, `outer` | right side ≤ 128 MB; right fields prefixed `right.` by default |
| `append` | UNION ALL: stack two result sets | handy for "this week vs last week" |
| `joinNested` | attach all matches as an array field | one-to-many without multiplying rows |

```dql
data record(order = "o1", sku = "TK-TENT-2P", qty = 1),
     record(order = "o2", sku = "TK-STOVE-01", qty = 3)
| lookup [ data record(sku = "TK-TENT-2P", price = 249.0), record(sku = "TK-STOVE-01", price = 49.0) ],
    sourceField: sku, lookupField: sku, fields: { price }
| fieldsAdd revenue = qty * price
```

```dql
data record(service = "checkout", errors = 12), record(service = "payments", errors = 3)
| join [ data record(service = "checkout", owner = "team-orders"), record(service = "payments", owner = "team-money") ],
    on: { service }, fields: { owner }
```

Different key names on each side: `on: { left[dt.entity.host] == right[id] }`.

## 2. Arrays: `expand` and array functions
```dql
data record(order = "o1", skus = array("TK-TENT-2P", "TK-STOVE-01", "TK-STOVE-01"))
| fieldsAdd items = arraySize(skus), distinct_items = arraySize(arrayDistinct(skus))
| expand sku = skus
| summarize units = count(), by: { sku }
```
`timeseries` results are arrays too: use `arrayAvg`, `arraySum`, `arrayFirst`, `arrayLast` to reduce them.

## 3. Parsing with DPL (Dynatrace Pattern Language)
`parse field, "PATTERN"` extracts named fields. DPL patterns are whitespace-separated **matchers**; literal text goes in single quotes; `MATCHER:name` exports a field.

| Matcher | Matches |
|---|---|
| `INT` / `INTEGER` | integer |
| `IPADDR` (`IPV4ADDR`) | IP address |
| `LD` | "line data": any text up to the next matcher |
| `EOL` | end of line |
| `HTTPDATE` | an Apache/NGINX access-log date |
| `JSON` | a JSON structure |

```dql
data record(content = "2026-12-01 10:00:01 ERROR payment gateway timeout order=a1b2 latency_ms=5012")
| parse content, "LD 'order=' LD:order ' latency_ms=' INT:latency_ms"
| fields order, latency_ms
```

```dql
data record(content = "117.16.75.9 - - [14/Mar/2016:23:34:25 +0200] GET /setup.php HTTP/1.1 404 474")
| parse content, "IPADDR:client LD '[' HTTPDATE:time ']' LD:request"
```

Structured JSON logs: `jsonExtract` (put `fields` before it so the schema is known):
```dql
fetch logs, from: -15m
| filter startsWith(content, "{")
| fields timestamp, content
| jsonExtract content
| limit 20
```
Pro move: parse **once at ingest** with OpenPipeline (Module 08) instead of in every query. Query-time parsing is for exploration.

## 4. Metrics with `timeseries`
```dql
timeseries cpu = avg(dt.host.cpu.usage), by: { dt.entity.host }, from: -24h, interval: 1h
| fieldsAdd avg_cpu = arrayAvg(cpu)
| sort avg_cpu desc
```

Week-over-week with `shift:`:
```dql
timeseries now_cpu = avg(dt.host.cpu.usage), from: -24h
| append [ timeseries last_week_cpu = avg(dt.host.cpu.usage), from: -24h, shift: -7d ]
```
Other `timeseries` options: `filter:` (before aggregation, cheaper), `rollup:`, `rate:`, `nonempty:`, `union:`, `bins:`. Discover metric keys with `metrics` (last 10 days only):
```dql
metrics
| filter startsWith(metric.key, "dt.host.")
| fields metric.key
| dedup metric.key
| limit 50
```

## 5. Topology: Smartscape in DQL
```dql
smartscapeNodes HOST
| fields id, name, type
| limit 10
```
```dql
smartscapeNodes PROCESS
| traverse runs_on, HOST, direction: forward, fieldsKeep: name
| limit 20
```
- `smartscapeNodes TYPE` (or `{ HOST, PROCESS }`, or wildcards like `"*EC2*"`), `smartscapeEdges runs_on`, `traverse edgeType, targetType [, direction: forward|backward]`.
- Node types include `HOST`, `PROCESS`, `CONTAINER`, `K8S_POD`, `K8S_NAMESPACE`, `K8S_DEPLOYMENT`, `K8S_CLUSTER`, `AWS_EC2_INSTANCE`...; edge types include `runs_on`, `belongs_to`, `is_attached_to`. The Semantic Dictionary lists them all.
- Classic alternative you'll still meet: `fetch dt.entity.host`, `fetch dt.entity.service` and the `entityName()` / `entityAttr()` / `classicEntitySelector()` functions.

## 6. Problems and events
```dql
fetch dt.davis.problems, from: -7d
| filter not(dt.davis.is_duplicate)
| summarize problems = count(), by: { event.category }
| sort problems desc
```
```dql
fetch dt.davis.events, from: -24h
| filter event.category == "AVAILABILITY" and event.status == "ACTIVE"
| fields event.start, event.name, event.status
```
- `dt.davis.problems` / `dt.davis.events` are **views of the latest state**; `dt.davis.problems.snapshots` / `dt.davis.events.snapshots` hold every state change (use them for "how did this problem evolve?").
- `event.category`: `AVAILABILITY`, `ERROR`, `SLOWDOWN`, `RESOURCE_CONTENTION`, `CUSTOM_ALERT`, `MONITORING_UNAVAILABLE`, `INFO`. `event.status`: `ACTIVE` / `CLOSED`.
- Always filter `not(dt.davis.is_duplicate)` when counting problems.

## 7. Performance and cost: the pro checklist
Grail queries scan data, and scanning costs time and (on DPS) money.
1. **Narrow the timeframe** first (`from: -1h` beats `-30d`).
2. **Filter early**, ideally on indexed or common fields, before `parse`, `fieldsAdd` or `lookup`.
3. **Select fields early** (`fields`/`fieldsKeep`) when you only need a few.
4. **Target buckets**: `fetch logs, bucket: { "default_logs" }` skips the rest.
5. **Sample** big exploratory counts, then correct by the ratio:
```dql
fetch logs, from: -7d, samplingRatio: 100
| summarize errors = countIf(loglevel == "ERROR") * takeAny(dt.system.sampling_ratio)
```
6. Know the guard rail: `scanLimitGBytes` defaults to **500 GB** per query (`-1` = unlimited, use with care).
7. Use `fieldsSummary` to profile a field cheaply:
```dql
fetch logs, from: -1h, samplingRatio: 1000
| fieldsSummary log.source, topValues: 10, extrapolateSamples: true
```

## 8. Field-name reality check (2026)
The Semantic Dictionary is moving entity references to **Smartscape** names. On spans and logs, `dt.entity.service` / `dt.entity.host` are *deprecated* in favour of `dt.smartscape.service` / `dt.smartscape.host`, and `request.is_failed` in favour of `transaction.is_failed` (+ `transaction.is_endpoint_request`). Many tenants and docs still use the old names. Check with `describe` or by expanding a record, and write queries against what *your* tenant has.

## Hands-on
Do the 15 exercises in **[exercises.md](exercises.md)**.

## Check yourself
<details><summary>1. `lookup` vs `join`: which can multiply rows?</summary>`join` (one row per match). `lookup` keeps only the top match, so row count never grows.</details>
<details><summary>2. A teammate parses JSON logs with `parse` in 20 dashboard tiles. Better approach?</summary>Parse once at ingest with an OpenPipeline processor so fields are stored ready to query. Faster and cheaper.</details>
<details><summary>3. Your count of problems looks twice as high as the Problems app. What did you forget?</summary>`filter not(dt.davis.is_duplicate)`.</details>
<details><summary>4. You need an exact error count over 30 days of logs. Can you use samplingRatio?</summary>Not for an exact number: sampling extrapolates. Use it to explore, then run the exact query on the narrowest timeframe and bucket that answers the question.</details>

## Sources
- Correlation and join commands: https://docs.dynatrace.com/latest/reference/dynatrace-query-language/commands/correlation-and-join-commands.md
- Smartscape commands: https://docs.dynatrace.com/latest/reference/dynatrace-query-language/commands/smartscape-commands.md
- DPL: https://docs.dynatrace.com/docs/platform/grail/dynatrace-pattern-language
- Davis Semantic Dictionary: https://docs.dynatrace.com/latest/reference/semantic-dictionary/davis.md
