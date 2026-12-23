from __future__ import annotations

import pytest

from heart_forecast.models import error_metrics, evaluate_methods, forecast_values


def test_naive_forecast_repeats_last_observation() -> None:
    assert forecast_values([3, 4, 5], 3, "naive") == [5.0, 5.0, 5.0]


def test_moving_average_uses_recent_window() -> None:
    assert forecast_values([1, 2, 3, 9], 2, "moving_average", window=2) == [6.0, 6.0]


def test_linear_trend_projects_and_clips_at_zero() -> None:
    assert forecast_values([2, 4, 6], 2, "linear_trend") == pytest.approx([8, 10])
    assert forecast_values([3, 2, 1], 2, "linear_trend") == [0.0, 0.0]


def test_seasonal_naive_repeats_latest_pattern() -> None:
    result = forecast_values(
        [1, 2, 3, 4, 5, 6, 7], 9, "seasonal_naive", season_length=7
    )
    assert result == [1, 2, 3, 4, 5, 6, 7, 1, 2]


@pytest.mark.parametrize("horizon", [0, -1, 366, True])
def test_invalid_horizon_is_rejected(horizon: int) -> None:
    with pytest.raises(ValueError):
        forecast_values([1, 2], horizon, "naive")


def test_bad_history_and_method_are_rejected() -> None:
    with pytest.raises(ValueError, match="At least two"):
        forecast_values([1], 1, "naive")
    with pytest.raises(ValueError, match="finite"):
        forecast_values([1, float("nan")], 1, "naive")
    with pytest.raises(ValueError, match="Unknown method"):
        forecast_values([1, 2], 1, "magic")
    with pytest.raises(ValueError, match="at least 7"):
        forecast_values([1, 2, 3], 1, "seasonal_naive")


def test_error_metrics_and_zero_denominator() -> None:
    metrics = error_metrics([10, 20], [12, 18])
    assert metrics["mae"] == 2
    assert metrics["rmse"] == pytest.approx(2)
    assert metrics["mean_error"] == 0
    assert metrics["wape_percent"] == pytest.approx(4 / 30 * 100)
    assert error_metrics([0, 0], [0, 0])["wape_percent"] is None


@pytest.mark.parametrize(
    ("actual", "predicted", "expected_bias"),
    [([10], [13], 3), ([10], [7], -3)],
)
def test_mean_error_shows_over_and_underforecast_bias(
    actual: list[float], predicted: list[float], expected_bias: float
) -> None:
    assert error_metrics(actual, predicted)["mean_error"] == expected_bias


def test_metrics_and_averages_handle_large_finite_values() -> None:
    assert forecast_values([1e308, 1e308], 1, "moving_average") == [1e308]
    assert forecast_values([1e308, 1e308], 1, "linear_trend") == [1e308]
    metrics = error_metrics([1e308, 1e308], [0, 0])
    assert metrics["mae"] == pytest.approx(1e308)
    assert metrics["rmse"] == pytest.approx(1e308)
    assert metrics["mean_error"] == pytest.approx(-1e308)
    assert metrics["wape_percent"] == pytest.approx(100)


@pytest.mark.parametrize("history", [[True, 1], ["2", 1]])
def test_invalid_numeric_history_is_rejected(history: list[object]) -> None:
    with pytest.raises(ValueError):
        forecast_values(history, 1, "naive")


def test_integer_outside_float_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        forecast_values([10**10000, 1], 1, "naive")


@pytest.mark.parametrize(
    ("actual", "predicted"),
    [([True], [1]), ([1], ["1"]), ([float("inf")], [1])],
)
def test_invalid_numeric_metric_inputs_are_rejected(
    actual: list[object], predicted: list[object]
) -> None:
    with pytest.raises(ValueError):
        error_metrics(actual, predicted)


def test_expanding_window_evaluation_returns_supported_models() -> None:
    results = evaluate_methods([10, 11, 12, 13, 14, 15, 16, 17, 18], test_size=2)
    assert results
    assert results[0]["mae"] is not None
    assert all(item["observations"] == 2 for item in results)


def test_backtesting_evaluates_the_requested_forecast_horizon() -> None:
    history = [float(value) for value in range(1, 13)]
    results = evaluate_methods(
        history, test_size=3, forecast_horizon=3, season_length=7
    )
    linear = next(result for result in results if result["method"] == "linear_trend")
    assert linear["mae"] == pytest.approx(0)
    assert linear["observations"] == 3


def test_backtesting_rejects_horizon_without_enough_history() -> None:
    with pytest.raises(ValueError, match="at least 4 observations"):
        evaluate_methods([1, 2, 3], test_size=1, forecast_horizon=2)
