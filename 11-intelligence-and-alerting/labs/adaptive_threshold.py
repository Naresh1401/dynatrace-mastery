"""A transparent model of Dynatrace's documented *auto-adaptive threshold* logic.

What the docs say (docs.dynatrace.com, "Auto-adaptive thresholds", checked Dec 2026):

* reference data  = the metric's per-minute values over the previous 7 days
* baseline        = the 99th percentile of that reference data
* signal fluctuation = the interquartile range (75th - 25th percentile)
* threshold       = baseline + n x signal fluctuation   (n = "number of signal fluctuations")
* recalculated daily, separately for every entity
* an event is raised when 3 minutes out of a sliding 5-minute window violate it
  (both numbers are configurable; the window can be up to 60 minutes)

This is NOT Dynatrace source code. It reproduces the published rules so you can
reason about *why* an alert did or did not fire, and test settings offline
before you change them in a tenant.

    python adaptive_threshold.py      # runs a small demo scenario
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

MINUTES_PER_DAY = 24 * 60


def percentile(values: Sequence[float], p: float) -> float:
    """Linear-interpolation percentile (same method as numpy's default)."""
    if not values:
        raise ValueError("no values")
    if not 0 <= p <= 100:
        raise ValueError("p must be within 0..100")
    xs = sorted(values)
    rank = (len(xs) - 1) * p / 100
    lo, hi = math.floor(rank), math.ceil(rank)
    return xs[lo] + (xs[hi] - xs[lo]) * (rank - lo)


@dataclass(frozen=True)
class Threshold:
    baseline: float
    fluctuation: float
    n_fluctuations: float

    @property
    def value(self) -> float:
        return self.baseline + self.n_fluctuations * self.fluctuation


def auto_adaptive_threshold(reference: Sequence[float], n_fluctuations: float = 1.0) -> Threshold:
    """Threshold from the last 7 days of per-minute values (the documented recipe)."""
    if len(reference) < MINUTES_PER_DAY:
        raise ValueError("need at least one day of per-minute reference data (7 days is what Dynatrace uses)")
    baseline = percentile(reference, 99)
    iqr = percentile(reference, 75) - percentile(reference, 25)
    return Threshold(baseline, iqr, n_fluctuations)


def violations(series: Sequence[float], threshold: float, *, above: bool = True) -> list[bool]:
    return [(v > threshold) if above else (v < threshold) for v in series]


def sliding_window_events(flags: Sequence[bool], *, violating: int = 3, window: int = 5) -> list[int]:
    """Minute indexes at which an event would be *raised*.

    The condition holds at minute i when at least `violating` of the last
    `window` minutes (i-window+1 .. i) violate. An event is raised on the first
    minute the condition holds after it did not. (Dynatrace has separate,
    configurable de-alerting rules for closing events; this model only raises.)
    """
    if not 1 <= violating <= window <= 60:
        raise ValueError("need 1 <= violating <= window <= 60")
    raised, active = [], False
    for i in range(len(flags)):
        recent = flags[max(0, i - window + 1): i + 1]
        holds = sum(recent) >= violating
        if holds and not active:
            raised.append(i)
        active = holds
    return raised


def demo_reference(days: int = 7, seed: int = 7) -> list[float]:
    """Checkout response time (ms) per minute: daily traffic shape plus noise."""
    rng = random.Random(seed)
    out = []
    for minute in range(days * MINUTES_PER_DAY):
        hour = (minute % MINUTES_PER_DAY) / 60
        daily = 40 * math.sin(math.pi * max(0.0, hour - 7) / 15) if 7 <= hour <= 22 else 0
        out.append(180 + daily + rng.gauss(0, 12))
    return out


def main() -> None:
    reference = demo_reference()
    t = auto_adaptive_threshold(reference, n_fluctuations=2)
    print(f"baseline (p99)       = {t.baseline:7.1f} ms")
    print(f"signal fluctuation   = {t.fluctuation:7.1f} ms (IQR)")
    print(f"threshold (n = 2)    = {t.value:7.1f} ms")

    today = demo_reference(days=1, seed=99)
    # 10:00-10:06 a slow payment gateway adds ~120 ms; 15:00-15:01 a 2-minute blip
    for m in range(600, 607):
        today[m] += 120
    for m in range(900, 902):
        today[m] += 120
    raised = sliding_window_events(violations(today, t.value))
    print("events raised at     =", [f"{m // 60:02d}:{m % 60:02d}" for m in raised])
    print("(the 2-minute blip at 15:00 does not alert: 2 of 5 minutes is below the 3-of-5 rule)")


if __name__ == "__main__":
    main()
