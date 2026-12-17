"""A small, dependency-light Dynatrace API client for learning (and real use).

Dynatrace has two API families, on two hosts, with two auth schemes:

| Family                | Host                                   | Auth header                         |
|-----------------------|----------------------------------------|-------------------------------------|
| Environment API v2    | https://<env-id>.live.dynatrace.com    | Authorization: Api-Token <token>    |
| ("Classic" APIs)      |   /api/v2/...                          |   (classic access token, scoped)    |
| Platform APIs         | https://<env-id>.apps.dynatrace.com    | Authorization: Bearer <token>       |
| (Grail, AppEngine...) |   /platform/...                        |   (platform token or OAuth token)   |

This client covers the calls you need most often:

* problems (paged with nextPageKey)      GET  /api/v2/problems
* custom events (deployments etc.)       POST /api/v2/events/ingest
* logs                                   POST /api/v2/logs/ingest
* metrics (line protocol)                POST /api/v2/metrics/ingest
* business events                        POST /api/v2/bizevents/ingest
* DQL queries on Grail (execute + poll)  POST /platform/storage/query/v1/query:execute
                                         GET  /platform/storage/query/v1/query:poll
* an OAuth access token (client credentials) from https://sso.dynatrace.com/sso/oauth2/token

Every call retries 429 / 502 / 503 / 504 with exponential backoff (honouring
Retry-After), which is what the Dynatrace docs ask clients to do.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass

import httpx

RETRYABLE = {429, 502, 503, 504}
SSO_TOKEN_URL = "https://sso.dynatrace.com/sso/oauth2/token"
QUERY_PATH = "/platform/storage/query/v1"

# Event types accepted by POST /api/v2/events/ingest (Environment API v2 reference)
EVENT_TYPES = {
    "AVAILABILITY_EVENT",
    "CUSTOM_ALERT",
    "CUSTOM_ANNOTATION",
    "CUSTOM_CONFIGURATION",
    "CUSTOM_DEPLOYMENT",
    "CUSTOM_INFO",
    "ERROR_EVENT",
    "MARKED_FOR_TERMINATION",
    "PERFORMANCE_EVENT",
    "RESOURCE_CONTENTION_EVENT",
    "WARNING",
}


class DynatraceError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = body


class QueryFailed(DynatraceError):
    pass


@dataclass
class QueryResult:
    records: list[dict]
    types: list[dict]
    metadata: dict


def _sleep_for(resp: httpx.Response, attempt: int, base: float) -> float:
    retry_after = resp.headers.get("Retry-After")
    if retry_after and retry_after.isdigit():
        return float(retry_after)
    return base * (2**attempt)


class _Base:
    def __init__(self, base_url: str, auth_header: str, *, http: httpx.Client | None,
                 max_retries: int, backoff: float, sleep=time.sleep):
        self._http = http or httpx.Client(timeout=30.0)
        self._base = base_url.rstrip("/")
        self._auth = auth_header
        self._max_retries = max_retries
        self._backoff = backoff
        self._sleep = sleep

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        headers = {"Authorization": self._auth, **kwargs.pop("headers", {})}
        for attempt in range(self._max_retries + 1):
            resp = self._http.request(method, f"{self._base}{path}", headers=headers, **kwargs)
            if resp.status_code in RETRYABLE and attempt < self._max_retries:
                self._sleep(_sleep_for(resp, attempt, self._backoff))
                continue
            if resp.status_code >= 400:
                raise DynatraceError(
                    f"{method} {path} -> HTTP {resp.status_code}", resp.status_code, resp.text
                )
            return resp
        raise AssertionError("unreachable")  # pragma: no cover


class EnvironmentApi(_Base):
    """Environment API v2 on https://<env-id>.live.dynatrace.com.

    A classic access token (dt0c01...) is sent as `Api-Token`. A platform token
    (dt0s16...) is sent as `Bearer`: the ingest endpoints accept platform tokens
    with the matching openpipeline:*:ingest permission, while read endpoints
    such as /api/v2/problems expect a classic token.
    """

    def __init__(self, env_url: str, api_token: str, *, http: httpx.Client | None = None,
                 max_retries: int = 3, backoff: float = 0.5, sleep=time.sleep):
        if ".apps." in env_url:
            raise ValueError("Environment API v2 lives on the *.live.dynatrace.com host, not *.apps.")
        scheme = "Bearer" if api_token.startswith("dt0s16.") else "Api-Token"
        super().__init__(env_url, f"{scheme} {api_token}", http=http,
                         max_retries=max_retries, backoff=backoff, sleep=sleep)

    # -- problems (scope: problems.read) -------------------------------------
    def problems(self, *, problem_selector: str | None = None, from_: str = "now-2h",
                 page_size: int = 100, fields: str | None = None) -> Iterator[dict]:
        """Yield every problem across all pages.

        Paging rule from the API reference: when you send nextPageKey you must
        omit every other query parameter except `fields`.
        """
        params: dict = {"from": from_, "pageSize": page_size}
        if problem_selector:
            params["problemSelector"] = problem_selector
        if fields:
            params["fields"] = fields
        while True:
            body = self._request("GET", "/api/v2/problems", params=params).json()
            yield from body.get("problems", [])
            next_key = body.get("nextPageKey")
            if not next_key:
                return
            params = {"nextPageKey": next_key}
            if fields:
                params["fields"] = fields

    # -- events (scope: events.ingest) ---------------------------------------
    def ingest_event(self, event_type: str, title: str, *, entity_selector: str | None = None,
                     properties: dict | None = None, timeout_minutes: int | None = None) -> dict:
        if event_type not in EVENT_TYPES:
            raise ValueError(f"unknown eventType {event_type!r}")
        payload: dict = {"eventType": event_type, "title": title}
        if entity_selector:
            payload["entitySelector"] = entity_selector
        if properties:
            payload["properties"] = {k: str(v) for k, v in properties.items()}
        if timeout_minutes is not None:
            payload["timeout"] = timeout_minutes
        return self._request("POST", "/api/v2/events/ingest", json=payload).json()

    def mark_deployment(self, service_selector: str, version: str, **properties) -> dict:
        """The single most useful event: tell Dynatrace you just deployed."""
        return self.ingest_event(
            "CUSTOM_DEPLOYMENT",
            f"Deployed {version}",
            entity_selector=service_selector,
            properties={"dt.event.deployment.version": version, **properties},
        )

    # -- logs (scope: logs.ingest) -------------------------------------------
    def ingest_logs(self, records: list[dict]) -> int:
        """Send log records. Each record's `content` is the message; other keys become attributes."""
        if not records or any("content" not in r for r in records):
            raise ValueError("each log record needs a 'content' field")
        resp = self._request("POST", "/api/v2/logs/ingest", json=records)
        return resp.status_code  # 204 = all accepted, 200 = partially accepted

    # -- metrics (scope: metrics.ingest) -------------------------------------
    def ingest_metrics(self, lines: list[str]) -> dict:
        """Send metric line protocol, e.g. 'trailkart.orders,region=eu count,delta=5'."""
        resp = self._request(
            "POST", "/api/v2/metrics/ingest",
            content="\n".join(lines).encode(),
            headers={"Content-Type": "text/plain; charset=utf-8"},
        )
        return resp.json() if resp.content else {}

    # -- business events (scope: bizevents.ingest) ---------------------------
    def ingest_bizevent(self, event: dict) -> int:
        resp = self._request("POST", "/api/v2/bizevents/ingest", json=event)
        return resp.status_code


def metric_line(key: str, value: float | int | None = None, *, dimensions: dict | None = None,
                delta: float | None = None, timestamp_ms: int | None = None) -> str:
    """Build one line of the Dynatrace metric ingestion protocol.

    metric_line("cpu.temp", 17.2, dimensions={"host": "a"})  -> 'cpu.temp,host=a 17.2'
    metric_line("orders", delta=5)                           -> 'orders count,delta=5'

    Dimension values are written bare when they are simple (as in the protocol
    reference's examples) and quoted, with " and \\ escaped, when they contain
    anything else, such as spaces, commas or quotes.
    """
    if (value is None) == (delta is None):
        raise ValueError("give exactly one of value (gauge) or delta (counter)")
    dims = ""
    if dimensions:
        parts = []
        for k, v in dimensions.items():
            text = str(v)
            if text and all(c.isalnum() or c in "-_.:/" for c in text):
                parts.append(f"{k}={text}")
            else:
                escaped = text.replace("\\", "\\\\").replace('"', '\\"')
                parts.append(f'{k}="{escaped}"')
        dims = "," + ",".join(parts)
    payload = f"count,delta={delta}" if delta is not None else f"{value}"
    line = f"{key}{dims} {payload}"
    return f"{line} {timestamp_ms}" if timestamp_ms is not None else line


class PlatformApi(_Base):
    """Platform APIs on https://<env-id>.apps.dynatrace.com, platform token or OAuth bearer token."""

    def __init__(self, apps_url: str, bearer_token: str, *, http: httpx.Client | None = None,
                 max_retries: int = 3, backoff: float = 0.5, sleep=time.sleep,
                 poll_interval: float = 1.0):
        if ".live." in apps_url:
            raise ValueError("Platform APIs live on the *.apps.dynatrace.com host, not *.live.")
        super().__init__(apps_url, f"Bearer {bearer_token}", http=http,
                         max_retries=max_retries, backoff=backoff, sleep=sleep)
        self._poll_interval = poll_interval

    def query(self, dql: str, *, timeframe_start: str | None = None, timeframe_end: str | None = None,
              max_result_records: int | None = None, request_timeout_ms: int = 10_000,
              max_polls: int = 120) -> QueryResult:
        """Run a DQL query on Grail and wait for the result.

        Needs storage:<table>:read AND storage:buckets:read (for example
        storage:logs:read + storage:buckets:read for `fetch logs`).
        """
        body: dict = {"query": dql, "requestTimeoutMilliseconds": request_timeout_ms}
        if timeframe_start:
            body["defaultTimeframeStart"] = timeframe_start
        if timeframe_end:
            body["defaultTimeframeEnd"] = timeframe_end
        if max_result_records:
            body["maxResultRecords"] = max_result_records

        state = self._request("POST", f"{QUERY_PATH}/query:execute", json=body).json()
        # Only the execute response carries the requestToken; poll responses do not
        # repeat it, so keep it from here for every later poll.
        token = state.get("requestToken")
        for _ in range(max_polls):
            status = state.get("state")
            if status == "SUCCEEDED":
                result = state.get("result") or {}
                return QueryResult(result.get("records", []), result.get("types", []), result.get("metadata", {}))
            if status in {"FAILED", "CANCELLED", "RESULT_GONE"}:
                raise QueryFailed(f"query ended in state {status}", body=json.dumps(state))
            if not token:
                raise QueryFailed("query is still running but no requestToken was returned")
            self._sleep(self._poll_interval)
            state = self._request(
                "GET", f"{QUERY_PATH}/query:poll",
                params={"request-token": token, "request-timeout-milliseconds": request_timeout_ms},
            ).json()
        raise QueryFailed(f"query did not finish after {max_polls} polls")


def oauth_token(client_id: str, client_secret: str, account_uuid: str, scopes: list[str], *,
                http: httpx.Client | None = None, token_url: str = SSO_TOKEN_URL) -> str:
    """Client-credentials flow for an OAuth client (scopes are space-separated in the request)."""
    http = http or httpx.Client(timeout=30.0)
    resp = http.post(
        token_url,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": " ".join(scopes),
            "resource": f"urn:dtaccount:{account_uuid}",
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if resp.status_code != 200:
        raise DynatraceError("OAuth token request failed", resp.status_code, resp.text)
    return resp.json()["access_token"]
