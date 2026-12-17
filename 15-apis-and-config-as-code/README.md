# Module 15: APIs, tokens and configuration as code

> **Goal:** call Dynatrace APIs with the right host and the right credentials, and manage configuration as code with Monaco or Terraform instead of clicking.

## 1. The two hosts (memorise this)
| Host | Serves | Auth |
|---|---|---|
| `https://<env-id>.live.dynatrace.com` | **Environment API v2** (`/api/v2/...`): problems, events, metrics/logs/bizevents ingest, settings; **OTLP** (`/api/v2/otlp`); DynaKube `apiUrl` (`.../api`) | `Authorization: Api-Token dt0c01...` (classic access token); ingest endpoints also take platform tokens |
| `https://<env-id>.apps.dynatrace.com` | the UI, **platform APIs** (`/platform/...`: Grail query, storage, automation, documents, IAM-scoped services), Monaco platform resources, MCP server | `Authorization: Bearer <platform token or OAuth token>` |

Wrong host = 401/404. Most "the API doesn't work" questions are this.

## 2. Credentials
| | Classic access token | Platform token | OAuth client |
|---|---|---|---|
| Looks like | `dt0c01.XXXX.YYYY` | `dt0s16.XXXX.YYYY` | client ID + secret |
| Header | `Api-Token <token>` | `Bearer <token>` | `Bearer <access token>` |
| Permissions | token **scopes** (`logs.ingest`, `metrics.ingest`, `events.ingest`, `settings.read`…) | **IAM permissions** of the user/service user that owns it | IAM permissions on the client |
| Works for | environment API | platform services (and the ingest endpoints that accept them) | platform services, automation, account management |
| In Latest Dynatrace | existing ones keep working; **you can't create new ones there** | ✔ the default | ✔ for machine-to-machine |

OAuth client-credentials flow:
```bash
curl -s -X POST https://sso.dynatrace.com/sso/oauth2/token \
  -d grant_type=client_credentials \
  -d client_id="$DT_CLIENT_ID" -d client_secret="$DT_CLIENT_SECRET" \
  -d scope="storage:logs:read storage:buckets:read" \
  -d resource="urn:dtaccount:$DT_ACCOUNT_UUID"
# -> {"access_token": "...", "expires_in": 300, ...}   tokens last 5 minutes: cache and refresh
```

## 3. Querying Grail by API
Two calls: **execute**, then **poll** until done.
```text
POST /platform/storage/query/v1/query:execute   body {"query": "...", "requestTimeoutMilliseconds": 10000, ...}
  -> {"state": "RUNNING", "requestToken": "..."}            (or SUCCEEDED with the result straight away)
GET  /platform/storage/query/v1/query:poll?request-token=...&request-timeout-milliseconds=10000
  -> {"state": "SUCCEEDED", "result": {"records": [...], "types": [...], "metadata": {...}}}
```
- States: `NOT_STARTED`, `RUNNING`, `SUCCEEDED`, `RESULT_GONE`, `CANCELLED`, `FAILED`.
- **Only the execute response carries `requestToken`**: keep it, poll responses don't repeat it.
- Results are kept for about a minute after the query finishes: fetch them promptly.
- Permissions: bucket **and** table rights, e.g. `storage:buckets:read` + `storage:logs:read`.

## 4. The `dtapi` client (tested)
[`dtapi/client.py`](dtapi/client.py) is a small, dependency-light client that gets these details right. 13 tests (with `respx`, no tenant needed) prove the request shapes:
| Function | Does |
|---|---|
| `EnvironmentApi.problems()` | yields every problem across pages (`nextPageKey` paging: on follow-up pages send **only** the key and `fields`) |
| `ingest_event()` / `mark_deployment()` | Events API v2, incl. `CUSTOM_DEPLOYMENT` with `dt.event.deployment.version` |
| `ingest_logs()` / `ingest_metrics()` / `ingest_bizevent()` | the three ingest APIs |
| `metric_line()` | line protocol, reproduces the docs' reference lines exactly |
| `PlatformApi.query()` | execute + poll, keeps the token from execute |
| `oauth_token()` | client-credentials flow |
| auth | classic tokens (`dt0c01`) go out as `Api-Token`, platform tokens (`dt0s16`) as `Bearer` |
| all | retry 429/502/503/504 with `Retry-After` or exponential backoff; refuse the wrong host (`.apps.` for environment API, `.live.` for platform) |

```bash
cd 15-apis-and-config-as-code && python -m pytest -q dtapi
```
```python
from dtapi import PlatformApi
grail = PlatformApi("https://<env-id>.apps.dynatrace.com", "<platform token>")
result = grail.query('fetch logs, from: -15m | filter loglevel == "ERROR" | summarize n = count(), by: { service.name }')
for row in result.records:
    print(row)
```
Official SDKs exist too (e.g. `@dynatrace-sdk/client-query` for JavaScript, used inside workflows/apps).

## 5. Configuration as code
Why: review changes in PRs, promote dev → prod identically, rebuild an environment, stop drift.

### Monaco (Dynatrace Configuration as Code CLI)
- Project layout: `manifest.yaml` (projects, environments, auth by **env var names**) + per-config `config.yaml` + JSON templates with `{{ .parameter }}`.
- Config types: `api` (classic config APIs), `settings` (Settings 2.0 schemas like `builtin:alerting.profile`), `automation` (`workflow`, `business-calendar`, `scheduling-rule`), `bucket`, `document` (dashboards/notebooks), `segment`, `slo-v2`, plus account-level `accounts` resources.
- Commands:
```bash
monaco deploy manifest.yaml --dry-run          # validate templates/references offline
monaco deploy manifest.yaml -e trailkart-dev   # apply to one environment
monaco download -e trailkart-dev               # pull existing config into a project
```
- Platform token auth (`platformToken:` in the manifest) needs CLI **2.24.0+**. OpenPipeline configuration support was **removed** from Monaco in October 2026: manage pipelines another way (UI, Terraform or API).

**The Go-template gotcha.** Monaco renders templates with Go templates, so workflow Jinja like `{{ result("count_errors") }}` would be eaten. Escape it:
```text
{{`{{`}} result("count_errors").rows {{`}}`}}
```
This repo's [`monaco/`](monaco/) project has an alerting profile, a 90-day logs bucket and a scheduled workflow. `tools/check_monaco.py` validates its structure, renders the templates and checks the JSON, and flags unescaped `{{` in workflow templates:
```bash
python tools/check_monaco.py
```

### Terraform (`dynatrace-oss/dynatrace` provider)
- Env vars: `DYNATRACE_ENV_URL`, `DYNATRACE_API_TOKEN`, `DYNATRACE_PLATFORM_TOKEN`, or `DT_CLIENT_ID` / `DT_CLIENT_SECRET` / `DT_ACCOUNT_ID` for OAuth.
- [`terraform/main.tf`](terraform/main.tf): the same alerting profile and bucket in HCL.
- Already clicked a lot together? **Export** it to HCL: `./terraform-provider-dynatrace -export <resource types>`.
- Some older resources are deprecated (e.g. `dynatrace_maintenance` in favour of the newer maintenance window resource). Read the resource page's notes.

### Monaco or Terraform?
Use **what your organisation already runs**. Terraform if infra is already in Terraform and you want one plan/apply. Monaco if you want Dynatrace-native JSON, the `download` round trip, and Dynatrace-specific types first. Don't manage the same object with both.

### dtctl
A newer kubectl-style CLI for Latest Dynatrace (`brew install dynatrace-oss/tap/dtctl`): handy for interactive work and scripting against platform resources. Check its README for the current command set.

## Hands-on
1. Create a platform token with `storage:logs:read` + `storage:buckets:read`, and run the `PlatformApi.query()` example against your trial.
2. Fetch your open problems with `EnvironmentApi.problems()` and print `displayId` and `title`. This read endpoint needs a classic token with `problems.read`; if your environment doesn't let you create one, get the same list with `PlatformApi.query()` and `fetch dt.davis.problems` (Module 11).
3. Run `monaco deploy manifest.yaml --dry-run` on the project (install the CLI from the Monaco releases page), then deploy it to your trial. Change `retentionDays` to 120 and redeploy: what does the diff look like?
4. `terraform plan` the same resources against a *different* trial environment, then compare the result in both tenants.

## Check yourself
<details><summary>1. A script with a classic token calls https://abc.apps.dynatrace.com/api/v2/problems and gets 404. Fix?</summary>Use `https://abc.live.dynatrace.com/api/v2/problems`: the environment API lives on `.live.`.</details>
<details><summary>2. You poll a query and your loop crashes with "requestToken missing". Why?</summary>Poll responses don't return the token. Keep the one from the execute response.</details>
<details><summary>3. A workflow deployed with Monaco runs but its Jinja expressions are blank. Why?</summary>Monaco's Go templating consumed `{{ }}`. Escape them with {{`{{`}} / {{`}}`}}.</details>
<details><summary>4. OAuth calls start failing with 401 after a few minutes. Why?</summary>Access tokens expire after 300 seconds: refresh before expiry.</details>

## Sources
- Grail Query API: https://docs.dynatrace.com/latest/reference/storage/platform-storage-query-v1.md and `@dynatrace-sdk/client-query` on npm
- Tokens and OAuth: https://docs.dynatrace.com/docs/manage/identity-access-management/access-tokens-and-oauth-clients
- Monaco: https://docs.dynatrace.com/docs/deliver/configuration-as-code/monaco · releases: https://github.com/Dynatrace/dynatrace-configuration-as-code/releases
- Terraform provider: https://registry.terraform.io/providers/dynatrace-oss/dynatrace/latest/docs
- dtctl: https://github.com/Dynatrace/dtctl
