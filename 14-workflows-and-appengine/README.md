# Module 14: Workflows, AppEngine and EdgeConnect

> **Goal:** automate the response to problems, schedules and deployments with Workflows, and know when to build a custom app.

## 1. Workflows (AutomationEngine)
A workflow = **trigger** + **tasks** (each an **action**), connected with conditions.

| Trigger | Fires when | Example |
|---|---|---|
| **On demand** | someone clicks Run, or an API call | CI calls a release gate after deploying |
| **Event** | a matching **problem**, **Davis event** or **event** (e.g. SDLC, bizevent) arrives | new `ERROR` problem on `team:payments` services |
| **Schedule** | cron / interval / business calendar | 08:00 weekday error digest |

Any **live** workflow can also be started by an API call, whatever its trigger.

### Built-in actions
**Run JavaScript**, **Execute DQL Query**, **HTTP Request**, **Request approval** (human in the loop), **Run Workflow** (sub-workflow). The Hub adds connector actions (chat, ticketing, cloud, Kubernetes…).

### Passing data between tasks
Expressions use Jinja: `{{ result("problem_to_ticket").title }}`, `{{ event()["event.name"] }}`. Task options add **conditions** (run only if…), **retry**, **loops** over a list, and **timeouts**.

### Run JavaScript facts
- Runs in the Dynatrace JavaScript runtime with the Dynatrace SDKs (`@dynatrace-sdk/automation-utils`, `@dynatrace-sdk/client-query`…).
- Limits: 120 seconds, 256 MB memory, 6 MB result.
- `fetch()` to external hosts only works for hosts in the **allowlist** (Settings > General > External requests, "New host pattern"). Relative calls to your own environment (`fetch('/api/v2/...')`) don't need it. Forgetting the allowlist is the #1 "my HTTP call fails" cause.

### Simple vs standard workflows
| | Simple | Standard |
|---|---|---|
| Tasks | one task, reduced options, restricted set of actions (no JavaScript) | multiple tasks, parallel branches, conditions, loops, JavaScript |
| Consumption | no workflow hours | consumes workflow hours |
| Use for | a single notification or query on a trigger | anything with logic |

## 2. Scripts in this module
| Script | Trigger | What it does |
|---|---|---|
| [`scripts/problem-to-ticket.js`](scripts/problem-to-ticket.js) | problem | maps a problem to a compact ticket payload (title, priority by category, affected entities, link) for a Jira/ServiceNow/HTTP task |
| [`scripts/deployment-gate.js`](scripts/deployment-gate.js) | on demand (from CI) | runs a DQL query for checkout's error rate over 15 minutes and returns `pass: false` above 1% |
| `../15-apis-and-config-as-code/monaco/trailkart/workflows/daily-error-digest.json` | schedule | weekday 08:00 UTC: query errors, post a digest to a webhook (as code, Module 15) |

Both scripts pass `node --check` in CI. They need the Dynatrace runtime to execute: paste them into a Run JavaScript task.

```mermaid
flowchart LR
  T[Problem trigger<br/>category ERROR, tag team:payments] --> A[Run JavaScript<br/>problem_to_ticket]
  A --> C{priority == P1?}
  C -->|yes| P[HTTP Request: page on-call]
  C -->|no| J[Create ticket]
  A --> Q[Execute DQL Query<br/>recent deploys on root cause]
  Q --> J
```

## 3. Auto-remediation, safely
1. **Start read-only**: enrich and notify.
2. Add **Request approval** before anything that changes production.
3. Only then automate fully, for well-understood fixes (restart a stuck pod, scale out, toggle a feature flag), and log every action back to Dynatrace as an event.

## 4. AppEngine: custom apps
- Build apps that run *inside* Dynatrace with the platform's data, auth and UI: internal tools, team-specific views, custom workflow actions.
- Tooling: `dt-app` (needs **Node.js 24**):
```bash
npx dt-app@latest create      # scaffold
npx dt-app dev                # local dev server against your environment
npx dt-app deploy             # deploy to the environment
```
- **App functions** are the backend part (TypeScript running in Dynatrace).
- Build an app when you need UI + logic that dashboards/notebooks/workflows can't express. Don't build one for what a dashboard can do.

## 5. EdgeConnect
"Securely connects Dynatrace apps and workflows to internal systems." A small component you run inside your network; HTTP requests from workflows/apps to matching internal hosts are routed through it. Use it for on-prem ticketing, CMDBs, internal APIs, without opening inbound firewall holes.

## Hands-on (trial)
1. Build the **problem → ticket** workflow: problem trigger (TrailKart services), Run JavaScript with `problem-to-ticket.js`, then an HTTP Request to `https://webhook.site/...` (add the host to the allowlist first). Trigger it with payments chaos.
2. Build the **release gate**: on-demand workflow with `deployment-gate.js`. Call it via API from a shell script and fail the script when `pass` is false.
3. Bonus: scaffold an app with `dt-app` that lists TrailKart's last 10 orders from business events.

## Pro tips & traps
- **Idempotency**: problem triggers can fire again when a problem updates. Make ticket creation idempotent (search by `display_id` first).
- Keep secrets in the credential vault, not in workflow JSON or scripts.
- Version workflows as code (Monaco/Terraform, Module 15) once they matter.
- Remember the **Monaco gotcha**: workflow Jinja `{{ }}` collides with Monaco's Go templates; escape it (Module 15).

## Check yourself
<details><summary>1. Your Run JavaScript task's fetch to api.example.com fails with a policy error. Fix?</summary>Add the host to the external requests allowlist.</details>
<details><summary>2. How does a CI pipeline use a workflow as a release gate?</summary>Call the workflow by API (any live workflow can be triggered), wait for the result, fail the pipeline if the gate's result says fail.</details>
<details><summary>3. A workflow must call your on-prem ServiceNow. How, without exposing it to the internet?</summary>EdgeConnect inside your network.</details>

## Sources
- Workflows: https://docs.dynatrace.com/docs/analyze-explore-automate/workflows
- Run JavaScript action: https://docs.dynatrace.com/latest/operate/default-workflow-actions/run-javascript-workflow-action.md
- AppEngine / dt-app: https://developer.dynatrace.com/
- EdgeConnect: https://docs.dynatrace.com/latest/operate/edgeconnect-overview.md
