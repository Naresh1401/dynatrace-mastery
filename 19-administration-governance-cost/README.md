# Module 19: Administration, governance and cost

> **Goal:** run Dynatrace for a whole organisation: who can see what, how data is organised and retained, and what it costs.

## 1. Identity and access (IAM)
- **Users** (and **service users**, the identities automations such as workflows run as) belong to **groups**; **policies** are bound to groups and enforced at runtime.
- Policy statements:
```text
ALLOW storage:buckets:read, storage:logs:read
  WHERE storage:dt.security_context MATCH ("team-payments-*");
```
- Up to 100 statements per policy. Start from Dynatrace's default policies and add narrow custom ones.
- Reading data needs **two** rights: the bucket (`storage:buckets:read`) **and** the table (`storage:logs:read`, `storage:spans:read`, …). Missing one is the classic "I can see the app but my query returns nothing/forbidden".

### Record-level access: `dt.security_context`
Set `dt.security_context` on records in OpenPipeline's **Permission** stage (e.g. from `k8s.namespace.name` or a team tag), then write policies that `MATCH` it. Combined with **bucket-level** permissions (e.g. a separate bucket for security or audit logs), that's how multi-team environments stay least-privilege.

## 2. Segments (and management zones)
- **Segments** are the Latest Dynatrace way to **filter** data to a slice: a team, an app, an environment. Pick a segment on a dashboard, notebook or app and every query is filtered.
- Segments are about **focus**, not security. Access control is IAM (policies + security context).
- **Management zones** are the Classic mechanism that mixed both. You'll meet them in older tenants and migrations; for new work use segments for filtering and IAM for access.

## 3. Organising data: buckets and retention
(Details in Module 08.) Decide per data type and team:
| Data | Typical bucket choice |
|---|---|
| app logs | default (35 d) or team bucket |
| audit / compliance logs | custom bucket, long retention (1–7 years), restricted access |
| debug logs | short custom bucket (7 d) or drop at ingest |
| spans | default (10 d) is usually right |
| bizevents | longer if the business reports on them |

## 4. Licensing and cost: Dynatrace Platform Subscription (DPS)
- DPS is a commitment consumed by **capabilities** at rate-card prices: e.g. Full-Stack Monitoring, Infrastructure Monitoring, Foundation & Discovery, Mainframe Monitoring, log ingest/retain/query, events, Code Monitoring (Live Debugger), Application Security, RUM, Synthetic, AutomationEngine, and more.
- Cost drivers to watch: **ingest volume**, **retention** (longer = more), **query scans** (a dashboard scanning 30 days of logs every minute adds up), **monitoring mode** per host (Full-Stack vs Infrastructure vs Discovery), and **feature enablement** (security, Session Replay).
- OpenPipeline's **Product allocation** and **Cost allocation** stages attribute consumption to products and cost centres, so teams see what they spend.
- See actual consumption in Account Management (subscription and cost views).

### Cost-control checklist
1. Drop noise at ingest (health checks, DEBUG in prod).
2. Extract metrics from logs for dashboards and alerts instead of scanning logs.
3. Right-size retention per bucket.
4. Use OneAgent modes deliberately: Full-Stack where you need code-level detail, Infrastructure or Discovery elsewhere.
5. Narrow dashboard/query timeframes; use segments and bucket filters.
6. Review the biggest consumers monthly with the owning teams.

## 5. Running the platform
- **Environments**: separate prod and non-prod; promote config with Monaco/Terraform (Module 15).
- **Naming and tagging**: agree on `service.namespace`, `deployment.environment.name`, team ownership tags. Everything else (segments, policies, alerting profiles, cost allocation) depends on it.
- **Onboarding a team**: group + policies + segment + bucket/security context + alerting profile + dashboard template. Automate it.
- **Upgrades**: OneAgent/ActiveGate auto-update windows; Operator and DynaKube versions in Git (Module 04).

## Hands-on (trial)
1. Create a group `trailkart-readers` with a policy that can read only logs whose `dt.security_context` starts with `trailkart`. Set that context in the TrailKart pipeline's Permission stage (Module 08). Log in as a test user and verify.
2. Create a segment "TrailKart" (`service.namespace == "trailkart"`) and apply it to your dashboard.
3. Write the onboarding checklist for a new team as a Monaco project skeleton.

## Check yourself
<details><summary>1. A user can open Notebooks but `fetch logs` fails with a permission error. What's usually missing?</summary>Either the bucket permission (`storage:buckets:read`) or the table permission (`storage:logs:read`): both are needed.</details>
<details><summary>2. Segments or IAM for "team A must not see team B's logs"?</summary>IAM (policies, with `dt.security_context` and/or bucket permissions). Segments only filter views.</details>
<details><summary>3. Three ways to cut log cost without losing alerting?</summary>Drop noise at ingest, extract metrics for alerts/dashboards, shorten retention where it isn't needed (plus narrower queries).</details>

## Sources
- IAM policies: https://docs.dynatrace.com/docs/manage/identity-access-management/permission-management/manage-user-permissions-policies
- Record-level permissions: https://docs.dynatrace.com/docs/platform/grail/organize-data/assign-permissions-in-grail
- Segments: https://docs.dynatrace.com/docs/manage/segments
- DPS: https://docs.dynatrace.com/docs/manage/subscriptions-and-licensing/dynatrace-platform-subscription
