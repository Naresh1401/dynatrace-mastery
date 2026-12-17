from __future__ import annotations

import json

import httpx
import respx

import drill

CHECKOUT = drill.DEFAULT_URLS["checkout"]
PAYMENTS = drill.DEFAULT_URLS["payments"]


def test_every_scenario_targets_real_chaos_settings():
    allowed = {"latency_ms", "failure_rate", "n_plus_one"}
    for s in drill.SCENARIOS:
        assert s.chaos, s.key
        for service, settings in s.chaos.items():
            assert service in drill.DEFAULT_URLS
            assert set(settings) <= allowed
            if "n_plus_one" in settings:
                assert service == "checkout"  # only checkout implements N+1


def test_pick_is_reproducible_with_a_seed():
    assert drill.pick(3) == drill.pick(3)
    assert {drill.pick(seed).key for seed in range(50)} == {s.key for s in drill.SCENARIOS}


@respx.mock
def test_start_resets_other_services_and_hides_the_answer(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("CHECKOUT_URL", raising=False)
    monkeypatch.delenv("PAYMENTS_URL", raising=False)
    checkout = respx.put(f"{CHECKOUT}/chaos").mock(return_value=httpx.Response(200, json={}))
    payments = respx.put(f"{PAYMENTS}/chaos").mock(return_value=httpx.Response(200, json={}))
    answer = tmp_path / "answer.json"

    seed = next(s for s in range(100) if drill.pick(s).key == "payments-failing")
    assert drill.main(["start", "--seed", str(seed)], client=httpx.Client(), answer_file=answer) == 0

    assert json.loads(checkout.calls[0].request.content) == {}
    assert json.loads(payments.calls[0].request.content) == {"failure_rate": 0.4}
    out = capsys.readouterr().out
    assert "gateway" not in out.lower() and "Payment gateway errors" not in out  # no spoilers
    assert json.loads(answer.read_text()) == {"key": "payments-failing"}

    drill.main(["reveal"], client=httpx.Client(), answer_file=answer)
    assert "Payment gateway errors" in capsys.readouterr().out


@respx.mock
def test_reset_turns_chaos_off_everywhere(tmp_path, monkeypatch):
    monkeypatch.delenv("CHECKOUT_URL", raising=False)
    monkeypatch.delenv("PAYMENTS_URL", raising=False)
    routes = [respx.put(f"{u}/chaos").mock(return_value=httpx.Response(200, json={}))
              for u in (CHECKOUT, PAYMENTS)]
    answer = tmp_path / "answer.json"
    answer.write_text('{"key": "payments-slow"}')
    assert drill.main(["reset"], client=httpx.Client(), answer_file=answer) == 0
    assert all(json.loads(r.calls[0].request.content) == {} for r in routes)
    assert not answer.exists()


def test_reveal_without_a_drill_fails_cleanly(tmp_path):
    assert drill.main(["reveal"], client=httpx.Client(), answer_file=tmp_path / "none.json") == 1
