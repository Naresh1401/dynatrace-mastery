import math

import pytest

from slo_calc import (
    SRE_WORKBOOK_RULES,
    budget_minutes,
    burn_rate,
    error_budget_pp,
    error_budget_remaining_fraction,
    evaluate,
    hours_to_exhaustion,
    sli,
)


def test_sli():
    assert sli(999, 1000) == pytest.approx(99.9)
    assert sli(0, 0) == 100.0  # no traffic is not a violation
    with pytest.raises(ValueError):
        sli(5, 4)


def test_error_budget_definitions():
    assert error_budget_pp(99.95, 99.9) == pytest.approx(0.05)
    assert error_budget_remaining_fraction(99.95, 99.9) == pytest.approx(0.5)
    assert error_budget_remaining_fraction(99.8, 99.9) == pytest.approx(-1.0)  # breached by a whole budget


def test_burn_rate_matches_the_dynatrace_dql_formula():
    # (100 - sli) / (100 - target)
    assert burn_rate(99.9, 99.9) == pytest.approx(1.0)
    assert burn_rate(98.56, 99.9) == pytest.approx(14.4)
    assert burn_rate(100.0, 99.9) == 0.0


def test_budget_minutes_classic_numbers():
    assert budget_minutes(99.9, 30) == pytest.approx(43.2)
    assert budget_minutes(99.0, 30) == pytest.approx(432.0)


def test_hours_to_exhaustion():
    # 50% of a 720h budget left, burning at 2x -> 180h
    assert hours_to_exhaustion(0.5, 2.0, 720) == pytest.approx(180.0)
    assert math.isinf(hours_to_exhaustion(0.5, 0.0, 720))
    assert hours_to_exhaustion(-0.2, 3.0, 720) == 0.0


def test_multiwindow_needs_both_windows():
    target = 99.9
    # long window burning fast, short window recovered -> no page
    # (6h/30m/3d at 99.95% = burning at 0.5x, i.e. comfortably within budget)
    recovered = {"1h": 98.0, "5m": 100.0, "6h": 99.95, "30m": 99.95, "3d": 99.95}
    assert evaluate(SRE_WORKBOOK_RULES, recovered, target) == []
    # both windows burning at > 14.4x -> fast-burn page
    burning = {**recovered, "5m": 98.0}
    assert [r.name for r in evaluate(SRE_WORKBOOK_RULES, burning, target)] == ["fast burn"]


def test_target_validation():
    with pytest.raises(ValueError):
        burn_rate(99, 100)
