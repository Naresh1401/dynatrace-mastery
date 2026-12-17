# DQL cheatsheet

## Shape of a query
```dql
fetch logs, from: -1h
| filter loglevel == "ERROR"
| summarize errors = count(), by: { service.name }
| sort errors desc
| limit 10
```
Defaults: timeframe 2 h (if neither UI nor query sets one), 1,000 records returned, 500 GB scan limit.

## Data sources
| Start with | For |
|---|---|
| `fetch logs` / `spans` / `events` / `bizevents` / `security.events` | records |
| `fetch user.events` / `user.sessions` | RUM |
| `fetch dt.davis.problems` / `dt.davis.events` (+ `.snapshots`) | problems / events |
| `timeseries avg(metric.key), by: { dim }` | metrics |
| `smartscapeNodes`, `smartscapeEdges`, `traverse` | topology |
| `data record(a = 1), record(a = 2)` | test data |
| `describe logs` | which fields exist |

## Commands you'll use daily
| Command | Example |
|---|---|
| filter / filterOut | `filter service.name == "checkout"` · `filterOut loglevel == "DEBUG"` (keeps nulls!) |
| search | `search "timeout"` |
| fields / fieldsAdd / fieldsRemove / fieldsRename | `fieldsAdd ms = duration / 1000000` |
| summarize | `summarize n = count(), p95 = percentile(duration, 95), by: { endpoint.name }` |
| makeTimeseries | `makeTimeseries errors = countIf(loglevel == "ERROR"), interval: 5m` |
| sort / limit | `sort n desc` · `limit 20` |
| parse | `parse content, "LD 'user=' LD:user ' '"` |
| dedup | `dedup trace.id, sort: { timestamp desc }` (without `sort:` it keeps a random record) |
| lookup | `lookup [fetch ...], sourceField: a, lookupField: b` (top match only) |
| join | `join [fetch ...], on: { trace.id }, kind: leftOuter` (inner, leftOuter, outer) |
| append | `append [fetch ...]` |
| expand | `expand items` |

## Functions you'll reach for
`count()`, `countIf(cond)`, `countDistinct(x)` (approximate), `sum`, `avg`, `min`, `max`, `percentile(x, 95)`, `takeFirst(x)`, `collectDistinct(x)`
`if(cond, a, else: b)`, `coalesce(a, b)`, `isNull(x)`, `isNotNull(x)`, `in(x, { "a", "b" })`
`contains(s, "x")`, `startsWith`, `endsWith`, `matchesPhrase(content, "connection refused")`, `lower`, `upper`, `concat`, `splitString`
`round(x, decimals: 2)`, `toDouble`, `toLong`, `toString`
`now()`, `bin(timestamp, 5m)`, `arrayAvg(series)` (on `timeseries` results)

## Gotchas
- Span `duration` is **nanoseconds**.
- `filterOut cond` ≠ `filter not(cond)` when `cond` can be null.
- Count problems with `filter not(dt.davis.is_duplicate)`.
- `dt.entity.*` fields are deprecated in favour of `dt.smartscape.*`; check what your tenant has with `describe`.
- Narrow the timeframe and filter first: it's faster and cheaper.

## Five queries to know by heart
```dql
fetch spans, from: -1h
| filter span.kind == "server"
| summarize requests = count(), failed = countIf(span.status_code == "error"), p95 = percentile(duration, 95), by: { service.name }
```
```dql
fetch logs, from: -1h
| filter loglevel == "ERROR"
| summarize errors = count(), example = takeFirst(content), by: { service.name }
| sort errors desc
```
```dql
fetch dt.davis.problems, from: -24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fields display_id, event.name, event.category, event.start
```
```dql
timeseries cpu = avg(dt.host.cpu.usage), by: { dt.entity.host }, from: -6h
```
```dql
fetch bizevents, from: -24h
| filter event.type == "trailkart.order.placed"
| makeTimeseries orders = count(), interval: 1h
```
