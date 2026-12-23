from __future__ import annotations

import pytest

from heart_forecast.planning import build_capacity_plan


def test_capacity_plan_calculates_gap() -> None:
    forecasts = [
        {
            "resource": "icu_beds",
            "forecast": [{"prediction": 17.2}, {"prediction": 18.0}],
        }
    ]
    plan = build_capacity_plan(forecasts, {"icu_beds": 18}, target_utilization=0.9)
    assert plan[0]["estimated_required_capacity"] == 20
    assert plan[0]["additional_capacity_needed"] == 2
    assert plan[0]["status"] == "capacity_gap"


def test_capacity_plan_marks_resource_with_enough_capacity() -> None:
    forecasts = [{"resource": "ward_beds", "forecast": [{"prediction": 40.0}]}]
    plan = build_capacity_plan(forecasts, {"ward_beds": 60})
    assert plan[0]["additional_capacity_needed"] == 0
    assert plan[0]["status"] == "within_capacity"


def test_capacity_plan_skips_resources_without_current_capacity() -> None:
    forecasts = [{"resource": "icu_beds", "forecast": [{"prediction": 10.0}]}]
    assert build_capacity_plan(forecasts, {}) == []


@pytest.mark.parametrize(
    ("utilization", "factor", "message"),
    [
        (0, 1, "Target utilization"),
        (1.1, 1, "Target utilization"),
        (0.8, 0.9, "Safety factor"),
        (float("nan"), 1, "finite"),
        (0.8, float("inf"), "finite"),
        (True, 1, "finite"),
    ],
)
def test_capacity_plan_rejects_invalid_assumptions(
    utilization: object, factor: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build_capacity_plan([], {}, target_utilization=utilization, safety_factor=factor)


@pytest.mark.parametrize(
    "series",
    [
        [{"resource": "icu", "forecast": []}],
        [{"resource": "icu", "forecast": [{"prediction": -1}]}],
        [{"resource": "icu", "forecast": [{"prediction": float("nan")}]}],
        [{"resource": "icu", "forecast": [{"unexpected": 3}]}],
        [None],
    ],
)
def test_capacity_plan_rejects_malformed_forecast_points(series) -> None:
    with pytest.raises(ValueError):
        build_capacity_plan(series, {"icu": 10})


def test_capacity_plan_rejects_overflowing_capacity_requirement() -> None:
    forecasts = [{"resource": "icu", "forecast": [{"prediction": 1e308}]}]
    with pytest.raises(ValueError, match="supported numeric range"):
        build_capacity_plan(
            forecasts, {"icu": 10}, target_utilization=0.5, safety_factor=2
        )


def test_capacity_plan_rejects_duplicate_resource_forecasts() -> None:
    forecasts = [
        {"resource": "icu", "forecast": [{"prediction": 10}]},
        {"resource": "icu", "forecast": [{"prediction": 11}]},
    ]
    with pytest.raises(ValueError, match="Duplicate"):
        build_capacity_plan(forecasts, {"icu": 10})
