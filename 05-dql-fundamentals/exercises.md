# DQL fundamentals: 25 exercises

Run them in a **Notebook** in the Playground (or your trial). Try each one before opening the solution.
Exercises 1–15 use inline `data`, so the answer is the same everywhere. Exercises 16–25 use the Playground's real data, so your numbers will differ.

Every solution in this file is checked in CI by `tools/check_dql.py` (commands, functions, brackets).

---

### 1. Keep only server errors
Records: TrailKart requests with `service`, `status`. Keep only `status >= 500`.
<details><summary>Solution</summary>

```dql
data record(service = "checkout", status = 200),
     record(service = "checkout", status = 502),
     record(service = "payments", status = 402),
     record(service = "storefront", status = 503)
| filter status >= 500
```
</details>

### 2. Slow requests, slowest first, only two columns
Show `service` and `duration_ms` for requests over 1,000 ms, slowest first.
<details><summary>Solution</summary>

```dql
data record(service = "checkout", duration_ms = 120),
     record(service = "checkout", duration_ms = 3100),
     record(service = "payments", duration_ms = 1450),
     record(service = "storefront", duration_ms = 90)
| filter duration_ms > 1000
| fields service, duration_ms
| sort duration_ms desc
```
</details>

### 3. Requests per service
<details><summary>Solution</summary>

```dql
data record(service = "checkout"), record(service = "checkout"),
     record(service = "payments"), record(service = "storefront")
| summarize requests = count(), by: { service }
| sort requests desc
```
</details>

### 4. Error rate per service (%)
Errors are `status >= 500`. Round to one decimal.
<details><summary>Solution</summary>

```dql
data record(service = "checkout", status = 200), record(service = "checkout", status = 502),
     record(service = "checkout", status = 200), record(service = "payments", status = 200)
| summarize requests = count(), errors = countIf(status >= 500), by: { service }
| fieldsAdd error_rate_pct = round(100.0 * errors / requests, decimals: 1)
```
</details>

### 5. Latency profile per endpoint
Median, p95 and max of `duration_ms` per `endpoint`.
<details><summary>Solution</summary>

```dql
data record(endpoint = "POST /checkout", duration_ms = 140),
     record(endpoint = "POST /checkout", duration_ms = 220),
     record(endpoint = "POST /checkout", duration_ms = 2900),
     record(endpoint = "GET /products", duration_ms = 35),
     record(endpoint = "GET /products", duration_ms = 41)
| summarize p50 = median(duration_ms), p95 = percentile(duration_ms, 95), worst = max(duration_ms), by: { endpoint }
```
</details>

### 6. Classify outcomes
Add `outcome`: `server_error` for 5xx, `client_error` for 4xx, otherwise `ok`. Then count per outcome.
<details><summary>Solution</summary>

```dql
data record(status = 200), record(status = 201), record(status = 402),
     record(status = 404), record(status = 502)
| fieldsAdd outcome = if(status >= 500, "server_error", else: if(status >= 400, "client_error", else: "ok"))
| summarize n = count(), by: { outcome }
```
</details>

### 7. `filterOut` vs `filter not`: the null trap
Some records have no `region`. Compare the two queries below. Which keeps the record without a region, and why?
<details><summary>Solution</summary>

```dql
data record(order = "a", region = "eu"), record(order = "b", region = "us"), record(order = "c")
| filterOut region == "eu"
```

```dql
data record(order = "a", region = "eu"), record(order = "b", region = "us"), record(order = "c")
| filter not(region == "eu")
```
The first returns `b` and `c`: `filterOut` keeps records where the condition is null. The second returns only `b`: `not(null)` is null, and `filter` drops null.
</details>

### 8. Find a phrase in log content
Keep log lines that contain the phrase "gateway timed out" (any case).
<details><summary>Solution</summary>

```dql
data record(content = "Payment Gateway timed out after 5000 ms"),
     record(content = "order placed"),
     record(content = "gateway healthy")
| filter matchesPhrase(content, "gateway timed out")
```
</details>

### 9. Membership
Keep only `checkout` and `payments`.
<details><summary>Solution</summary>

```dql
data record(service = "checkout"), record(service = "payments"), record(service = "storefront")
| filter in(service, array("checkout", "payments"))
```
</details>

### 10. Latest record per customer
Each customer has several orders; keep only their most recent.
<details><summary>Solution</summary>

```dql
data record(customer = "c1", order = "o1", timestamp = toTimestamp("2026-12-01T10:00:00Z")),
     record(customer = "c1", order = "o2", timestamp = toTimestamp("2026-12-01T11:00:00Z")),
     record(customer = "c2", order = "o3", timestamp = toTimestamp("2026-12-01T09:30:00Z"))
| dedup customer, sort: { timestamp desc }
```
Without `sort:`, `dedup` keeps a *random* record per key.
</details>

### 11. Distinct customers per region
Use the exact distinct count.
<details><summary>Solution</summary>

```dql
data record(region = "eu", customer = "c1"), record(region = "eu", customer = "c1"),
     record(region = "eu", customer = "c2"), record(region = "us", customer = "c3")
| summarize customers = countDistinctExact(customer), by: { region }
```
</details>

### 12. Orders per hour as a chart
Turn order records into an hourly series between 09:00 and 12:00 UTC.
<details><summary>Solution</summary>

```dql
data record(timestamp = toTimestamp("2026-12-01T09:10:00Z")),
     record(timestamp = toTimestamp("2026-12-01T09:40:00Z")),
     record(timestamp = toTimestamp("2026-12-01T10:05:00Z")),
     record(timestamp = toTimestamp("2026-12-01T11:55:00Z"))
| makeTimeseries orders = count(), interval: 1h, from: toTimestamp("2026-12-01T09:00:00Z"), to: toTimestamp("2026-12-01T12:00:00Z")
```
Switch the Notebook visualisation to a bar or line chart.
</details>

### 13. Which endpoints does each service expose?
<details><summary>Solution</summary>

```dql
data record(service = "checkout", endpoint = "POST /orders"),
     record(service = "checkout", endpoint = "GET /products"),
     record(service = "checkout", endpoint = "POST /orders"),
     record(service = "payments", endpoint = "POST /charge")
| summarize endpoints = collectDistinct(endpoint), by: { service }
```
</details>

### 14. Rename and drop
Rename `svc` to `service`, drop every field whose name starts with `debug_`.
<details><summary>Solution</summary>

```dql
data record(svc = "checkout", debug_a = 1, debug_b = 2, status = 200)
| fieldsRename service = svc
| fieldsRemove "debug_*"
```
</details>

### 15. Top 3 by two keys
Sort by `errors` descending, then `service` ascending; keep the top 3.
<details><summary>Solution</summary>

```dql
data record(service = "a", errors = 5), record(service = "b", errors = 9),
     record(service = "c", errors = 5), record(service = "d", errors = 1)
| sort errors desc, service asc
| limit 3
```
</details>

---
## Playground data (16–25)

### 16. What fields do logs have?
<details><summary>Solution</summary>

```dql
describe logs
```
</details>

### 17. Log volume by level, last hour
<details><summary>Solution</summary>

```dql
fetch logs, from: -1h
| summarize records = count(), by: { loglevel }
| sort records desc
```
</details>

### 18. Top 10 log sources by volume
<details><summary>Solution</summary>

```dql
fetch logs, from: -1h
| summarize records = count(), by: { log.source }
| sort records desc
| limit 10
```
</details>

### 19. Error logs per 5 minutes, as a chart
<details><summary>Solution</summary>

```dql
fetch logs, from: -6h
| filter loglevel == "ERROR"
| makeTimeseries errors = count(), interval: 5m
```
</details>

### 20. Every log mentioning "timeout"
<details><summary>Solution</summary>

```dql
fetch logs, from: -1h
| search "timeout"
| fields timestamp, loglevel, content
| sort timestamp desc
| limit 50
```
</details>

### 21. Server spans per service
<details><summary>Solution</summary>

```dql
fetch spans, from: -1h
| filter span.kind == "server"
| summarize requests = count(), by: { service.name }
| sort requests desc
```
</details>

### 22. p95 latency per endpoint of the busiest service
Pick a service name from exercise 21.
<details><summary>Solution</summary>

```dql
fetch spans, from: -1h
| filter span.kind == "server" and service.name == "frontend"
| summarize requests = count(), p95 = percentile(duration, 95), by: { endpoint.name }
| sort p95 desc
```
`duration` is a duration (stored in nanoseconds), so `p95` displays as a time. Replace `frontend` with a real name.
</details>

### 23. Failed spans per service
<details><summary>Solution</summary>

```dql
fetch spans, from: -1h
| filter span.kind == "server"
| summarize total = count(), failed = countIf(span.status_code == "error"), by: { service.name }
| fieldsAdd failure_pct = round(100.0 * failed / total, decimals: 2)
| sort failure_pct desc
```
</details>

### 24. Active problems right now
<details><summary>Solution</summary>

```dql
fetch dt.davis.problems
| filter not(dt.davis.is_duplicate)
| filter event.status == "ACTIVE"
| fields display_id, event.name, event.category, event.start
```
</details>

### 25. The five busiest hosts by average CPU
<details><summary>Solution</summary>

```dql
timeseries cpu = avg(dt.host.cpu.usage), by: { dt.entity.host }, from: -2h
| fieldsAdd avg_cpu = arrayAvg(cpu)
| sort avg_cpu desc
| limit 5
```
`timeseries` returns one record per host with an array of values; `arrayAvg` reduces it to one number for sorting.
</details>
