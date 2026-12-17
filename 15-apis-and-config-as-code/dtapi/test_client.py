"""Tests run against a mocked Dynatrace (respx), so they prove the client follows
the documented contract: hosts, auth headers, paging rules, retries, query polling.
"""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from dtapi import DynatraceError, EnvironmentApi, PlatformApi, QueryFailed, metric_line, oauth_token

LIVE = "https://abc12345.live.dynatrace.com"
APPS = "https://abc12345.apps.dynatrace.com"


def no_sleep(_seconds):
    pass


@respx.mock
def test_problems_follow_next_page_key_and_drop_other_params():
    route = respx.get(f"{LIVE}/api/v2/problems").mock(
        side_effect=[
            httpx.Response(200, json={"problems": [{"problemId": "p1"}], "nextPageKey": "KEY2"}),
            httpx.Response(200, json={"problems": [{"problemId": "p2"}], "nextPageKey": None}),
        ]
    )
    api = EnvironmentApi(LIVE, "dt0c01.TOKEN", sleep=no_sleep)
    ids = [p["problemId"] for p in api.problems(problem_selector='status("open")', fields="+evidenceDetails")]
    assert ids == ["p1", "p2"]

    first, second = route.calls[0].request, route.calls[1].request
    assert first.headers["Authorization"] == "Api-Token dt0c01.TOKEN"
    assert first.url.params["problemSelector"] == 'status("open")'
    # documented rule: with nextPageKey, send nothing else except `fields`
    assert dict(second.url.params) == {"nextPageKey": "KEY2", "fields": "+evidenceDetails"}


@respx.mock
def test_retries_on_429_using_retry_after_then_succeeds():
    slept = []
    respx.post(f"{LIVE}/api/v2/events/ingest").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "2"}),
            httpx.Response(503),
            httpx.Response(201, json={"reportCount": 1, "eventIngestResults": [{"status": "OK"}]}),
        ]
    )
    api = EnvironmentApi(LIVE, "t", sleep=slept.append, backoff=0.5)
    out = api.mark_deployment('type(SERVICE),entityName.equals("checkout")', "1.4.2", team="payments")
    assert out["eventIngestResults"][0]["status"] == "OK"
    assert slept == [2.0, 1.0]  # Retry-After honoured, then exponential backoff (0.5 * 2**1)


@respx.mock
def test_deployment_event_payload():
    route = respx.post(f"{LIVE}/api/v2/events/ingest").mock(return_value=httpx.Response(201, json={}))
    EnvironmentApi(LIVE, "t").mark_deployment('type(SERVICE),entityName.equals("checkout")', "1.4.2")
    sent = json.loads(route.calls[0].request.content)
    assert sent["eventType"] == "CUSTOM_DEPLOYMENT"
    assert sent["entitySelector"].startswith("type(SERVICE)")
    assert sent["properties"]["dt.event.deployment.version"] == "1.4.2"


def test_unknown_event_type_is_rejected_locally():
    with pytest.raises(ValueError):
        EnvironmentApi(LIVE, "t").ingest_event("CUSTOM_DEPLOY", "typo")


@respx.mock
def test_errors_surface_status_and_body():
    respx.post(f"{LIVE}/api/v2/logs/ingest").mock(return_value=httpx.Response(400, text="bad json"))
    with pytest.raises(DynatraceError) as err:
        EnvironmentApi(LIVE, "t").ingest_logs([{"content": "hello"}])
    assert err.value.status == 400 and err.value.body == "bad json"


def test_log_records_need_content():
    with pytest.raises(ValueError):
        EnvironmentApi(LIVE, "t").ingest_logs([{"message": "no content field"}])


@respx.mock
def test_metric_ingest_sends_line_protocol_as_text():
    route = respx.post(f"{LIVE}/api/v2/metrics/ingest").mock(
        return_value=httpx.Response(202, json={"linesOk": 2, "linesInvalid": 0})
    )
    out = EnvironmentApi(LIVE, "t").ingest_metrics([
        metric_line("trailkart.orders", delta=5, dimensions={"region": "eu"}),
        metric_line("trailkart.queue.depth", 17),
    ])
    req = route.calls[0].request
    assert req.headers["Content-Type"].startswith("text/plain")
    assert req.content.decode() == "trailkart.orders,region=eu count,delta=5\ntrailkart.queue.depth 17"
    assert out["linesOk"] == 2


@respx.mock
def test_platform_token_is_sent_as_bearer_on_ingest():
    route = respx.post(f"{LIVE}/api/v2/bizevents/ingest").mock(return_value=httpx.Response(202))
    api = EnvironmentApi(LIVE, "dt0s16.PLATFORM", sleep=no_sleep)
    assert api.ingest_bizevent({"event.type": "trailkart.order.placed"}) == 202
    assert route.calls[0].request.headers["Authorization"] == "Bearer dt0s16.PLATFORM"


def test_metric_line_reproduces_the_protocol_reference_examples():
    # Example lines copied verbatim from the metric ingestion protocol reference
    assert (
        metric_line("mymetric", 1000, dimensions={"team": "teamA", "businessapp": "hr"}, timestamp_ms=1609459200000)
        == "mymetric,team=teamA,businessapp=hr 1000 1609459200000"
    )
    assert metric_line("new_user_count", delta=50, dimensions={"region": "EAST"}) == "new_user_count,region=EAST count,delta=50"
    # values that are not simple tokens get quoted and escaped
    assert metric_line("m", 1, dimensions={"q": 'say "hi"'}) == 'm,q="say \\"hi\\"" 1'
    assert metric_line("m", 1, dimensions={"path": "a b"}) == 'm,path="a b" 1'
    with pytest.raises(ValueError):
        metric_line("m")


def test_hosts_are_not_mixed_up():
    with pytest.raises(ValueError):
        EnvironmentApi(APPS, "t")
    with pytest.raises(ValueError):
        PlatformApi(LIVE, "t")


@respx.mock
def test_grail_query_executes_then_polls_until_succeeded():
    execute = respx.post(f"{APPS}/platform/storage/query/v1/query:execute").mock(
        return_value=httpx.Response(202, json={"state": "RUNNING", "requestToken": "tok-1", "ttlSeconds": 60})
    )
    poll = respx.get(f"{APPS}/platform/storage/query/v1/query:poll").mock(
        side_effect=[
            httpx.Response(200, json={"state": "RUNNING", "progress": 50}),
            httpx.Response(200, json={
                "state": "SUCCEEDED",
                "result": {"records": [{"loglevel": "ERROR", "c": "3"}], "types": [], "metadata": {"grail": {}}},
            }),
        ]
    )
    api = PlatformApi(APPS, "dt0s16.PLATFORM", sleep=no_sleep)
    result = api.query("fetch logs | summarize c = count(), by: {loglevel}", timeframe_start="-1h")
    assert result.records == [{"loglevel": "ERROR", "c": "3"}]

    sent = json.loads(execute.calls[0].request.content)
    assert sent["query"].startswith("fetch logs")
    assert sent["defaultTimeframeStart"] == "-1h"
    assert execute.calls[0].request.headers["Authorization"] == "Bearer dt0s16.PLATFORM"
    assert poll.calls[0].request.url.params["request-token"] == "tok-1"
    assert len(poll.calls) == 2


@respx.mock
def test_grail_query_failure_states_raise():
    respx.post(f"{APPS}/platform/storage/query/v1/query:execute").mock(
        return_value=httpx.Response(200, json={"state": "FAILED"})
    )
    with pytest.raises(QueryFailed):
        PlatformApi(APPS, "t", sleep=no_sleep).query("fetch nothing")


@respx.mock
def test_oauth_client_credentials_request():
    route = respx.post("https://sso.dynatrace.com/sso/oauth2/token").mock(
        return_value=httpx.Response(200, json={"access_token": "eyJ...", "expires_in": 300})
    )
    token = oauth_token("dt0s02.CLIENT", "secret", "1234-uuid", ["storage:logs:read", "storage:buckets:read"])
    assert token == "eyJ..."
    form = dict(x.split("=", 1) for x in route.calls[0].request.content.decode().split("&"))
    assert form["grant_type"] == "client_credentials"
    assert form["scope"] == "storage%3Alogs%3Aread+storage%3Abuckets%3Aread"
    assert form["resource"] == "urn%3Adtaccount%3A1234-uuid"
