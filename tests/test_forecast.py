from __future__ import annotations

from datetime import date, timedelta

import pytest

from heart_forecast.data import Observation
from heart_forecast.forecast import run_forecast


def sample_observations() -> list[Observation]:
    start = date(2026, 1, 1)
    return [
        Observation(start + timedelta(days=index), "icu_beds", float(10 + index % 3))
        for index in range(21)
    ]


def test_forecast_creates_daily_dates_and_selects_a_model() -> None:
    result = run_forecast(sample_observations(), 3, "auto")
    assert result["forecast_horizon_days"] == 3
    series = result["series"][0]
    assert series["selected_method"] in {
        "naive", "moving_average", "linear_trend", "seasonal_naive"
    }
    assert series["evaluation_horizon_days"] == 3
    assert series["evaluation"]
    assert all(metric["observations"] == 7 for metric in series["evaluation"])
    assert [point["date"] for point in series["forecast"]] == [
        "2026-01-22", "2026-01-23", "2026-01-24"
    ]


def test_short_history_falls_back_to_one_step_model_evaluation() -> None:
    result = run_forecast(sample_observations()[:5], 14, "auto")
    series = result["series"][0]
    assert series["evaluation_horizon_days"] == 1
    assert series["evaluation"]


@pytest.mark.parametrize("demand", [True, "12", float("inf")])
def test_forecast_rejects_invalid_direct_observation_values(demand: object) -> None:
    observations = sample_observations()
    observations[0] = Observation(observations[0].day, "icu_beds", demand)
    with pytest.raises(ValueError, match="Demand values"):
        run_forecast(observations, 2, "naive")


def test_forecast_rejects_integer_outside_float_range() -> None:
    observations = sample_observations()
    observations[0] = Observation(observations[0].day, "icu_beds", 10**10000)
    with pytest.raises(ValueError, match="Demand values"):
        run_forecast(observations, 2, "naive")


def test_forecast_with_capacity_file_includes_plan() -> None:
    result = run_forecast(
        sample_observations(), 2, "naive", current_capacities={"icu_beds": 8}
    )
    assert result["capacity_plan"][0]["additional_capacity_needed"] > 0
