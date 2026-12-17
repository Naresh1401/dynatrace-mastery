"""Blind troubleshooting drills for TrailKart.

Picks a fault at random, injects it through the services' /chaos endpoints, and
hides the answer until you've found it in Dynatrace yourself.

    python drill.py start            # inject a random scenario (answer saved, not shown)
    python drill.py start --seed 3   # reproducible pick
    python drill.py hint             # one nudge
    python drill.py reveal           # show what was injected
    python drill.py reset            # turn all chaos off
    python drill.py list             # show every scenario (spoilers!)

Service URLs default to the docker compose ports and can be overridden with
CHECKOUT_URL and PAYMENTS_URL.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

ANSWER_FILE = Path(__file__).with_name(".drill-answer.json")


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    chaos: dict[str, dict]  # service -> settings to PUT
    hint: str
    root_cause: str
    evidence: str


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        "payments-slow",
        "Slow payment gateway",
        {"payments": {"latency_ms": 1500}},
        "Checkout got slower. Is checkout itself slow, or something it waits for?",
        "payments: the 'authorize card' call to the gateway takes ~1.5 s.",
        "Distributed Tracing: the critical path of a slow storefront trace ends in payments' "
        "'authorize card' CLIENT span; checkout's own spans are fast.",
    ),
    Scenario(
        "payments-failing",
        "Payment gateway errors",
        {"payments": {"failure_rate": 0.4}},
        "Customers see errors on checkout. Which service is the first to fail?",
        "payments: ~40% of gateway calls fail, payments answers 502, checkout and storefront pass it on.",
        "Failed traces: the deepest failing span is in payments; its ERROR logs say 'payment gateway failed'. "
        "Storefront and checkout errors are symptoms, not the cause.",
    ),
    Scenario(
        "checkout-db-slow",
        "Slow database",
        {"checkout": {"latency_ms": 700}},
        "Checkout is slow but payments looks normal. Where does checkout spend its time?",
        "checkout: the SELECT products query takes ~0.7 s.",
        "Checkout traces: the 'SELECT products' CLIENT span dominates; payments spans are normal.",
    ),
    Scenario(
        "checkout-n-plus-one",
        "N+1 queries",
        {"checkout": {"n_plus_one": True, "latency_ms": 60}},
        "Checkout latency grows with cart size. Count the database spans per trace.",
        "checkout: inventory lookup runs one SELECT per cart item instead of one per order (N+1).",
        "Checkout traces show several identical 'SELECT products ... WHERE sku = ?' spans per request; "
        "latency correlates with item count.",
    ),
    Scenario(
        "payments-flaky-and-slow",
        "Degraded gateway (slow and flaky)",
        {"payments": {"latency_ms": 900, "failure_rate": 0.15}},
        "Two symptoms at once. Are they the same root cause?",
        "payments: the gateway is both slow (~0.9 s) and failing ~15% of the time.",
        "Slow and failed traces both end in payments' 'authorize card' span: one root cause, two symptoms.",
    ),
)

DEFAULT_URLS = {"checkout": "http://localhost:8002", "payments": "http://localhost:8003"}


def service_urls() -> dict[str, str]:
    return {
        "checkout": os.getenv("CHECKOUT_URL", DEFAULT_URLS["checkout"]),
        "payments": os.getenv("PAYMENTS_URL", DEFAULT_URLS["payments"]),
    }


def apply(chaos: dict[str, dict], client: httpx.Client, urls: dict[str, str]) -> None:
    """Reset every service, then apply this scenario's settings."""
    for service, base in urls.items():
        settings = chaos.get(service, {})
        resp = client.put(f"{base}/chaos", json=settings)
        resp.raise_for_status()


def pick(seed: int | None) -> Scenario:
    return random.Random(seed).choice(SCENARIOS)


def main(argv: list[str] | None = None, *, client: httpx.Client | None = None,
         answer_file: Path = ANSWER_FILE) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["start", "hint", "reveal", "reset", "list"])
    parser.add_argument("--seed", type=int)
    args = parser.parse_args(argv)
    client = client or httpx.Client(timeout=10.0)
    urls = service_urls()

    if args.command == "list":
        for s in SCENARIOS:
            print(f"{s.key:26} {s.title}")
        return 0

    if args.command == "reset":
        apply({}, client, urls)
        answer_file.unlink(missing_ok=True)
        print("chaos off on", ", ".join(urls))
        return 0

    if args.command == "start":
        scenario = pick(args.seed)
        apply(scenario.chaos, client, urls)
        answer_file.write_text(json.dumps({"key": scenario.key}))
        print("Fault injected. Keep loadgen.py running, give it 5-10 minutes, then investigate:")
        print("  1. What do users experience?  2. Which service is the root cause?  3. What's your evidence?")
        print("Run `python drill.py hint` if stuck, `python drill.py reveal` to check, `python drill.py reset` when done.")
        return 0

    if not answer_file.exists():
        print("No drill running. Start one with `python drill.py start`.", file=sys.stderr)
        return 1
    key = json.loads(answer_file.read_text())["key"]
    scenario = next(s for s in SCENARIOS if s.key == key)
    if args.command == "hint":
        print("Hint:", scenario.hint)
    else:
        print(f"Scenario:   {scenario.title}")
        print(f"Root cause: {scenario.root_cause}")
        print(f"Evidence:   {scenario.evidence}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
