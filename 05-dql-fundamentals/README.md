# Module 05: DQL fundamentals

> **Goal:** write DQL from a blank page: fetch, filter, shape, aggregate, chart. DQL is the single most important Dynatrace skill.

## Why it matters
Every app in Latest Dynatrace (Notebooks, Dashboards, Logs, SLOs, custom alerts, Workflows, the API, the MCP server) speaks **DQL (Dynatrace Query Language)**. If you can write DQL fluently, you can answer any question the data can answer.

## 1. Shape of a query
A query is a **pipeline**: a data-source command, then commands joined by `|`. Each command takes the records from the previous one.

```dql
fetch logs, from: -1h
| filter loglevel == "ERROR"
| summarize errors = count(), by: { service.name }
| sort errors desc
| limit 10
```

Read it aloud: *take the last hour of logs, keep errors, count them per service, biggest first, top 10.*

## 2. Data sources

| Command | Reads |
|---|---|
| `fetch logs` / `spans` / `events` / `bizevents` / `user.events` / `user.sessions` / `security.events` | records in Grail |
| `fetch dt.davis.problems`, `fetch dt.davis.events` | problems and Dynatrace Intelligence events |
| `fetch dt.entity.host` (and other `dt.entity.*`) | Classic entity tables |
| `timeseries` | metrics, as time series |
| `smartscapeNodes`, `smartscapeEdges` | topology (Module 06) |
| `data` | records you type in. Perfect for learning, tests and lookup tables |
| `describe` | the fields a data object has |

**Timeframe:** set by the UI picker or in the query (`from:`, `to:`, `timeframe:`). If neither the UI nor the API sets one, the default is **the last 2 hours**.

```dql
fetch logs, from: -24h, to: -2h
| limit 5
```

## 3. The core commands

| Command | Does | Example |
|---|---|---|
| `filter` | keep matching records | `filter loglevel == "ERROR"` |
| `filterOut` | drop matching records (records where the condition is *null* are kept) | `filterOut loglevel == "INFO"` |
| `search` | case-insensitive text search across fields | `search "timeout"` |
| `fields` | keep only these fields, in this order (can compute) | `fields timestamp, content` |
| `fieldsAdd` | add computed fields, keep the rest | `fieldsAdd slow = duration > 1s` |
| `fieldsRemove` / `fieldsKeep` / `fieldsRename` | drop / keep by name or pattern / rename | `fieldsRemove "k8s.*"` |
| `sort` | order (asc by default) | `sort timestamp desc` |
| `limit` | top N records (**1,000 are returned by default** without it) | `limit 20` |
| `dedup` | one record per key (random unless you add `sort:`) | `dedup host.name, sort: { timestamp desc }` |
| `summarize` | aggregate, optionally `by:` groups | `summarize c = count(), by: { status }` |
| `makeTimeseries` | turn records into a chartable time series | `makeTimeseries count(), interval: 5m` |
| `parse` | extract fields from text with DPL patterns | Module 06 |

## 4. Expressions you'll use daily
- Comparison: `==`, `!=`, `<`, `>=`; logic: `and`, `or`, `not`
- Text: `contains(content, "timeout")`, `startsWith(…)`, `matchesPhrase(content, "connection refused")` (token-based, case-insensitive), `matchesValue(service.name, "check*")` (wildcards), `lower()`, `concat()`
- Null-safety: `isNull(x)`, `isNotNull(x)`, `coalesce(a, b)`
- Membership: `in(service.name, array("checkout", "payments"))`
- Conditional: `if(status >= 500, "server error", else: "ok")`
- Durations: `250ms`, `5s`, `2m`, `1h`, `7d`; time: `now()`, `now() - 1h`
- Aggregations: `count()`, `countIf(cond)`, `sum`, `avg`, `min`, `max`, `median`, `percentile(x, 95)`, `countDistinct(x)` (approximate), `countDistinctExact(x)`, `collectDistinct(x)`, `takeFirst(x)`, `takeLast(x)`

## 5. Learn with inline data (runs in any environment, including the Playground)
`data` lets you practise every command without depending on what's in a tenant:

```dql
data record(service = "storefront", status = 200, duration_ms = 140),
     record(service = "checkout", status = 200, duration_ms = 120),
     record(service = "checkout", status = 502, duration_ms = 3100),
     record(service = "payments", status = 402, duration_ms = 95),
     record(service = "payments", status = 200, duration_ms = 80)
| summarize requests = count(), errors = countIf(status >= 500), p95 = percentile(duration_ms, 95), by: { service }
| fieldsAdd error_rate_pct = round(100.0 * errors / requests, decimals: 1)
| sort error_rate_pct desc
```

## 6. Charting: `makeTimeseries` and `timeseries`
- **`makeTimeseries`** turns *records* (logs, spans, events) into series:
```dql
fetch logs, from: -6h
| filter loglevel == "ERROR" or loglevel == "SEVERE"
| makeTimeseries errors = count(), by: { loglevel }, interval: 5m
```
  Default is 120 bins; intervals must be well-known values (1, 2, 3, 5, 10, 15, 30 min; 1–24 h...). For spans, time comes from `start_time` (spans have no `timestamp`).
- **`timeseries`** reads *metrics*:
```dql
timeseries cpu = avg(dt.host.cpu.usage), by: { dt.entity.host }, from: -6h
```

## 7. Discover fields instead of guessing
```dql
describe logs
```
```dql
fetch logs, from: -15m
| limit 1
```
In a Notebook, expand a record to see every field. Field names follow the **Semantic Dictionary** (`content`, `loglevel`, `log.source`, `trace_id`, `service.name`, `k8s.namespace.name`...).

## Hands-on
Do the 25 exercises in **[exercises.md](exercises.md)** in the Playground (Notebooks). Exercises 1–15 use inline `data`, so they work anywhere; 16–25 use the Playground's own data.

## Pro tips & traps
- **Filter first, then shape, then aggregate.** Early `filter` and a tight timeframe make queries faster and cheaper.
- Field names with dots are normal (`service.name`). Names with spaces or odd characters need backticks.
- `filterOut x` is **not** the same as `filter not x`: records where `x` is null survive `filterOut`.
- `countDistinct` is approximate; use `countDistinctExact` when exactness matters (up to 1M values).
- Generative AI can write DQL for you (natural language → DQL, and "Explain query"). Treat it like a junior's draft: read it, run it on a small timeframe, check the numbers.

## Check yourself
<details><summary>1. A query returns exactly 1,000 rows and you expected more. Why?</summary>Without `limit`, DQL returns 1,000 records by default. Add a `limit` with a larger number or aggregate.</details>
<details><summary>2. Difference between `fields` and `fieldsAdd`?</summary>`fields` keeps only the listed fields; `fieldsAdd` adds fields and keeps everything else.</details>
<details><summary>3. You want error counts per 5 minutes per service from logs. Which command?</summary>`makeTimeseries count(), by: { service.name }, interval: 5m` after filtering to errors.</details>
<details><summary>4. What timeframe does a query use if neither the UI nor the query sets one?</summary>The last 2 hours.</details>

## Sources
- DQL commands: https://docs.dynatrace.com/docs/platform/grail/dynatrace-query-language/commands
- DQL functions: https://docs.dynatrace.com/latest/reference/dynatrace-query-language/functions.md
- Use DQL queries (guide): https://docs.dynatrace.com/docs/platform/grail/dynatrace-query-language/dql-guide
- Semantic Dictionary: https://docs.dynatrace.com/latest/reference/semantic-dictionary.md
