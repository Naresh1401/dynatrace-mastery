import pytest

from adaptive_threshold import (
    MINUTES_PER_DAY,
    auto_adaptive_threshold,
    demo_reference,
    percentile,
    sliding_window_events,
    violations,
)


def test_percentile_matches_linear_interpolation():
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile([10], 99) == 10
    assert percentile(list(range(101)), 99) == 99
    with pytest.raises(ValueError):
        percentile([], 50)


def test_threshold_is_p99_plus_n_times_iqr():
    ref = [float(i % 100) for i in range(7 * MINUTES_PER_DAY)]  # uniform 0..99
    t = auto_adaptive_threshold(ref, n_fluctuations=2)
    assert t.baseline == pytest.approx(98.0, abs=0.1)
    assert t.fluctuation == pytest.approx(49.5, abs=0.5)
    assert t.value == pytest.approx(t.baseline + 2 * t.fluctuation)


def test_more_fluctuations_means_a_less_sensitive_threshold():
    ref = demo_reference()
    assert auto_adaptive_threshold(ref, 1).value < auto_adaptive_threshold(ref, 3).value


def test_needs_enough_reference_data():
    with pytest.raises(ValueError):
        auto_adaptive_threshold([1.0] * 60)


def test_three_of_five_rule():
    f, T = False, True
    assert sliding_window_events([f, T, T, f, f, f]) == []          # 2 of 5: no event
    assert sliding_window_events([T, f, T, f, T]) == [4]             # 3 of 5, not consecutive: event
    assert sliding_window_events([T, T, T, T, T, T, T]) == [2]       # raised once, not every minute
    assert sliding_window_events([T, T, T, f, f, f, f, f, T, T, T]) == [2, 10]  # clears, then re-raises


def test_window_settings_are_validated():
    with pytest.raises(ValueError):
        sliding_window_events([True], violating=6, window=5)
    with pytest.raises(ValueError):
        sliding_window_events([True], violating=3, window=61)


def test_demo_scenario_alerts_on_the_sustained_slowdown_only():
    t = auto_adaptive_threshold(demo_reference(), n_fluctuations=2)
    today = demo_reference(days=1, seed=99)
    for m in range(600, 607):
        today[m] += 120
    for m in range(900, 902):
        today[m] += 120
    raised = sliding_window_events(violations(today, t.value))
    assert raised and all(600 <= m <= 606 for m in raised)
