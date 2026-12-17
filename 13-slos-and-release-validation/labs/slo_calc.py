"""SLO arithmetic you must be able to do in your head (and defend in a review).

Definitions match the Dynatrace SLO docs (checked Dec 2026):

* SLI           a percentage 0-100, e.g. good requests / all requests x 100
* SLO status    the SLI over the evaluation period
* error budget  SLO status - target   (in percentage points; negative = breached)
* burn rate     error rate / error budget, which Dynatrace computes in DQL as
                (100 - sli) / (100 - target)

Multi-window, multi-burn-rate alerting follows the Google SRE Workbook,
"Alerting on SLOs" (https://sre.google/workbook/alerting-on-slos/):
page on 14.4x over 1h (confirmed by 5m), page on 6x over 6h (confirmed by 30m),
open a ticket on 1x over 3d (confirmed by 6h).

    python slo_calc.py   # worked example for TrailKart checkout
"""

from __future__ import annotations

from dataclasses import dataclass


def sli(good: int, total: int) -> float:
    if total < 0 or good < 0 or good > total:
        raise ValueError("need 0 <= good <= total")
    return 100.0 if total == 0 else 100.0 * good / total


def error_budget_pp(status: float, target: float) -> float:
    """Remaining error budget in percentage points (Dynatrace's definition)."""
    return status - target


def error_budget_remaining_fraction(status: float, target: float) -> float:
    """Share of the whole budget left: 1.0 = untouched, 0 = spent, <0 = breached."""
    _check_target(target)
    return (status - target) / (100.0 - target)


def burn_rate(window_sli: float, target: float) -> float:
    """How fast the budget is being spent in a window: 1.0 = exactly on budget."""
    _check_target(target)
    return (100.0 - window_sli) / (100.0 - target)


def hours_to_exhaustion(remaining_fraction: float, rate: float, period_hours: float) -> float:
    """At the current burn rate, how long until the remaining budget is gone."""
    if rate <= 0:
        return float("inf")
    return max(0.0, remaining_fraction) * period_hours / rate


def budget_minutes(target: float, period_days: float) -> float:
    """Allowed 'bad minutes' for a time-slice SLO, e.g. 99.9% over 30d = 43.2 min."""
    _check_target(target)
    return period_days * 24 * 60 * (100.0 - target) / 100.0


@dataclass(frozen=True)
class BurnRule:
    name: str
    long_window: str
    short_window: str
    factor: float
    action: str


SRE_WORKBOOK_RULES = (
    BurnRule("fast burn", "1h", "5m", 14.4, "page"),
    BurnRule("medium burn", "6h", "30m", 6.0, "page"),
    BurnRule("slow burn", "3d", "6h", 1.0, "ticket"),
)


def evaluate(rules, window_slis: dict[str, float], target: float) -> list[BurnRule]:
    """Rules that fire: BOTH windows must burn faster than the factor.

    The long window proves it's significant; the short window proves it's
    still happening (so the alert stops soon after the fix).
    """
    fired = []
    for r in rules:
        if burn_rate(window_slis[r.long_window], target) >= r.factor and \
           burn_rate(window_slis[r.short_window], target) >= r.factor:
            fired.append(r)
    return fired


def _check_target(target: float) -> None:
    if not 0 < target < 100:
        raise ValueError("target must be between 0 and 100 (exclusive)")


def main() -> None:
    target = 99.5  # checkout: 99.5% of orders succeed, over 28 days
    status = sli(good=1_993_100, total=2_000_000)
    print(f"SLO status          = {status:.3f}%  (target {target}%)")
    print(f"error budget        = {error_budget_pp(status, target):+.3f} pp, "
          f"{error_budget_remaining_fraction(status, target):.0%} of the budget left")
    windows = {"5m": 92.0, "30m": 97.0, "1h": 92.5, "6h": 98.9, "3d": 99.4}
    for w, v in windows.items():
        print(f"burn rate {w:>3}       = {burn_rate(v, target):5.1f}x")
    fired = evaluate(SRE_WORKBOOK_RULES, windows, target)
    print("alerts              =", [f"{r.name} -> {r.action}" for r in fired] or "none")
    rate_1h = burn_rate(windows["1h"], target)
    left = error_budget_remaining_fraction(status, target)
    print(f"budget gone in      = {hours_to_exhaustion(left, rate_1h, 28 * 24):.1f} h at the 1h burn rate")


if __name__ == "__main__":
    main()
