from __future__ import annotations

from datetime import date, timedelta

import pytest

from heart_forecast.data import Observation
from heart_forecast.forecast import run_forecast
from heart_forecast.planning import build_capacity_plan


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
    assert [point["date"] for point in series["forecast"]] == [
        "2026-01-22", "2026-01-23", "2026-01-24"
    ]


def test_capacity_plan_computes_gap_and_skips_unknown_capacity() -> None:
    series = [{"resource": "icu_beds", "forecast": [{"prediction": 17.2}, {"prediction": 18.0}]}]
    plan = build_capacity_plan(series, {"icu_beds": 18}, target_utilization=0.9)
    assert plan[0]["estimated_required_capacity"] == 20
    assert plan[0]["additional_capacity_needed"] == 2
    assert plan[0]["status"] == "capacity_gap"
    assert build_capacity_plan(series, {}) == []


@pytest.mark.parametrize("utilization", [0, -1, 1.1])
def test_invalid_target_utilization_is_rejected(utilization: float) -> None:
    with pytest.raises(ValueError, match="Target utilization"):
        build_capacity_plan([], {}, target_utilization=utilization)


def test_forecast_with_capacity_file_includes_plan() -> None:
    result = run_forecast(sample_observations(), 2, "naive", current_capacities={"icu_beds": 8})
    assert result["capacity_plan"][0]["additional_capacity_needed"] > 0
