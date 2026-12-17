# Module 12: Dashboards and Notebooks

> **Goal:** build dashboards people actually use, and use Notebooks for investigations you can share and repeat.

## 1. Two tools, two jobs
| | **Dashboards** | **Notebooks** |
|---|---|---|
| Purpose | at-a-glance status for a team, wall screens, reviews | investigation, analysis, runbooks, postmortems |
| Shape | grid of tiles | top-to-bottom story: markdown + queries + results |
| Audience | many people, often non-experts | you, then whoever you share with |

Both are documents you can share, and both run DQL. A good investigation in a Notebook often becomes a dashboard tile.

## 2. Dashboards
- **Tiles**: **Query** tiles (DQL, shown as chart, single value, table…), **Explore** tiles (point-and-click), **Code** tiles (JavaScript for custom data) and **Markdown** tiles.
- **Variables** make one dashboard serve many teams: a variable `service` defined by a query, referenced in tiles as `$service` (the key comes from the name: "My Service" becomes `$My_Service`).
- **Segments** (Module 19) filter the whole dashboard to a slice of data (a team, an environment) without editing every query.
- **Generative help**: write a tile's query in natural language and let Dynatrace Assist (sometimes still labelled Davis CoPilot) draft the DQL. Always read the DQL before you trust it.
- **Ready-made dashboards** come with apps and extensions. Duplicate, then customise.
- You'll still meet **Dashboards Classic** in older tenants. New work belongs in the new Dashboards app; check your tenant's migration status before investing in Classic.

### A dashboard design that works
1. **Top row = the question the team gets asked**: "Are we OK?" Single values with thresholds: SLO status, error rate, orders per minute.
2. **Middle = trends**: the same signals over time, plus deployments.
3. **Bottom = where to look next**: top failing endpoints, slowest queries, links to Notebooks/runbooks.
4. Keep it under ~12 tiles. If people scroll, it's two dashboards.

Example tiles for TrailKart:
```dql
fetch spans, from: -1h
| filter service.namespace == "trailkart" and span.kind == "server"
| makeTimeseries requests = count(), errors = countIf(span.status_code == "error"), interval: 1m
```
```dql
fetch spans, from: -1h
| filter service.name == "checkout" and span.kind == "server"
| summarize p50 = percentile(duration, 50), p95 = percentile(duration, 95), p99 = percentile(duration, 99)
| fieldsAdd p95_ms = p95 / 1000000
```
```dql
fetch logs, from: -1h
| filter service.namespace == "trailkart" and loglevel == "ERROR"
| summarize errors = count(), example = takeFirst(content), by: { service.name }
| sort errors desc
```

## 3. Notebooks
- Sections of **markdown, DQL queries, and visualisations**, run top to bottom.
- Use them for: incident investigations (paste the query trail into the postmortem), runbooks ("run section 3 if checkout errors > 1%"), capacity analysis, teaching DQL to your team.
- Forecasting and anomaly analysis on a time series result are available from query results (Dynatrace Intelligence predictive/analyzer features).

## Hands-on
1. Build the **TrailKart overview** dashboard with the three tiles above and a `service` variable. Add markdown explaining what "good" looks like.
2. Run a chaos scenario (Module 07). Investigate in a **Notebook**: one section per question ("when did it start?", "which service?", "which span?", "which logs?"). Share it as if it were your postmortem.
3. Ask Dynatrace Assist for "orders per minute by outcome for the last hour" and compare its DQL with yours.

## Pro tips & traps
- **Every tile must answer a question someone asks.** Delete the rest.
- Single values without context lie. Add thresholds, a comparison to last week, or a sparkline.
- Expensive queries on a dashboard run for every viewer on every refresh. Narrow the timeframe, filter early, extract metrics at ingest (Module 08) for heavy tiles.
- Percentiles beat averages for latency. `duration` on spans is in **nanoseconds**: divide by 1,000,000 for milliseconds.

## Check yourself
<details><summary>1. Your dashboard shows average checkout latency 180 ms, yet users complain. What would you add?</summary>p95/p99 latency: averages hide the slow tail that users feel.</details>
<details><summary>2. Five teams want the same dashboard for their own services. Five copies?</summary>No: one dashboard with a variable (and/or segments).</details>
<details><summary>3. Dashboard or Notebook for an incident postmortem?</summary>Notebook: it tells the story with markdown and the exact queries, and others can rerun it.</details>

## Sources
- Dashboards: https://docs.dynatrace.com/docs/analyze-explore-automate/dashboards-and-notebooks/dashboards-new
- Notebooks: https://docs.dynatrace.com/docs/analyze-explore-automate/dashboards-and-notebooks/notebooks
- DQL functions (percentile, countIf, takeFirst): https://docs.dynatrace.com/latest/reference/dynatrace-query-language/functions.md
