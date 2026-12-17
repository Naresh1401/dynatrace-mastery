# DQL advanced: 15 exercises

1–8 use inline data (same answer everywhere); 9–15 use Playground data. Solutions are linted in CI.

### 1. Price lookup
Enrich order lines with a price table and compute `revenue` per order.
<details><summary>Solution</summary>

```dql
data record(order = "o1", sku = "TK-TENT-2P", qty = 1), record(order = "o1", sku = "TK-STOVE-01", qty = 2),
     record(order = "o2", sku = "TK-PACK-40", qty = 1)
| lookup [ data record(sku = "TK-TENT-2P", price = 249.0), record(sku = "TK-STOVE-01", price = 49.0),
                record(sku = "TK-PACK-40", price = 129.0) ],
    sourceField: sku, lookupField: sku, fields: { price }
| summarize revenue = sum(qty * price), by: { order }
```
</details>

### 2. Owners for failing services (left outer join)
Keep every service even if it has no owner.
<details><summary>Solution</summary>

```dql
data record(service = "checkout", errors = 12), record(service = "legacy-cron", errors = 4)
| join [ data record(service = "checkout", owner = "team-orders") ], kind: leftOuter, on: { service }, fields: { owner }
```
</details>

### 3. Stack two result sets
Show requests from "today" and "yesterday" in one table with a `day` column.
<details><summary>Solution</summary>

```dql
data record(day = "today", requests = 1200)
| append [ data record(day = "yesterday", requests = 1100) ]
```
</details>

### 4. Units sold per SKU from an array field
<details><summary>Solution</summary>

```dql
data record(order = "o1", skus = array("TK-TENT-2P", "TK-STOVE-01")),
     record(order = "o2", skus = array("TK-STOVE-01"))
| expand sku = skus
| summarize units = count(), by: { sku }
```
</details>

### 5. Parse a custom log line
Extract `order` and `latency_ms` (as a number), then average the latency.
<details><summary>Solution</summary>

```dql
data record(content = "WARN slow charge order=a1 latency_ms=2300"),
     record(content = "WARN slow charge order=b2 latency_ms=4100")
| parse content, "LD 'order=' LD:order ' latency_ms=' INT:latency_ms"
| summarize avg_latency_ms = avg(latency_ms), orders = collectDistinct(order)
```
</details>

### 6. Parse an access log and count status codes
<details><summary>Solution</summary>

```dql
data record(content = "10.0.0.7 GET /checkout 200"), record(content = "10.0.0.9 GET /checkout 502"),
     record(content = "10.0.0.7 GET /products 200")
| parse content, "IPADDR:client ' ' LD:method ' ' LD:path ' ' INT:status"
| summarize hits = count(), by: { status }
```
</details>

### 7. Hour-of-day traffic profile
Count orders per hour of day (UTC).
<details><summary>Solution</summary>

```dql
data record(timestamp = toTimestamp("2026-12-01T09:10:00Z")), record(timestamp = toTimestamp("2026-12-02T09:50:00Z")),
     record(timestamp = toTimestamp("2026-12-02T18:20:00Z"))
| fieldsAdd hour = getHour(timestamp)
| summarize orders = count(), by: { hour }
| sort hour asc
```
</details>

### 8. Burn rate per window from SLI values
For target 99.5, compute burn rate = (100 − sli) / (100 − target), the same formula the Dynatrace SLO docs use.
<details><summary>Solution</summary>

```dql
data record(window = "5m", sli = 92.0), record(window = "1h", sli = 92.5), record(window = "6h", sli = 98.9)
| fieldsAdd burn_rate = round((100 - sli) / (100 - 99.5), decimals: 1)
```
Check your result against `13-slos-and-release-validation/labs/slo_calc.py`.
</details>

### 9. Error logs with their service owner from a lookup table
<details><summary>Solution</summary>

```dql
fetch logs, from: -1h
| filter loglevel == "ERROR" and isNotNull(service.name)
| summarize errors = count(), by: { service.name }
| lookup [ data record(name = "frontend", team = "web"), record(name = "checkout", team = "orders") ],
    sourceField: service.name, lookupField: name, fields: { team }
| sort errors desc
```
</details>

### 10. Logs of one trace
Pick a `trace.id` from a failed span and fetch that trace's logs (logs use `trace_id`).
<details><summary>Solution</summary>

```dql
fetch spans, from: -1h
| filter span.status_code == "error"
| fields trace.id, service.name, span.name
| limit 1
```

```dql
fetch logs, from: -1h
| filter trace_id == "<paste the trace id>"
| sort timestamp asc
| fields timestamp, loglevel, service.name, content
```
Note the naming: spans have `trace.id`, logs have `trace_id`. If your values differ in format, compare as strings with `toString()`.
</details>

### 11. Top 5 hosts by average CPU, last 24 h, hourly
<details><summary>Solution</summary>

```dql
timeseries cpu = avg(dt.host.cpu.usage), by: { dt.entity.host }, from: -24h, interval: 1h
| fieldsAdd avg_cpu = arrayAvg(cpu)
| sort avg_cpu desc
| limit 5
```
</details>

### 12. What runs on each host?
<details><summary>Solution</summary>

```dql
smartscapeNodes PROCESS
| traverse runs_on, HOST, direction: forward, fieldsKeep: name
| limit 25
```
</details>

### 13. Problem categories this week, without duplicates
<details><summary>Solution</summary>

```dql
fetch dt.davis.problems, from: -7d
| filter not(dt.davis.is_duplicate)
| summarize problems = count(), by: { event.category }
| sort problems desc
```
</details>

### 14. Cheap estimate of a week of errors
<details><summary>Solution</summary>

```dql
fetch logs, from: -7d, samplingRatio: 100
| summarize est_errors = countIf(loglevel == "ERROR") * takeAny(dt.system.sampling_ratio)
```
</details>

### 15. Profile a field
Which values of `log.source` dominate?
<details><summary>Solution</summary>

```dql
fetch logs, from: -1h, samplingRatio: 1000
| fieldsSummary log.source, topValues: 10, extrapolateSamples: true
```
</details>
