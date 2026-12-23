"""Forecast orchestration across healthcare operational resource series."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from .data import Observation
from .models import METHODS, evaluate_methods, forecast_values
from .planning import build_capacity_plan


def run_forecast(
    observations: list[Observation],
    horizon: int,
    method: str = "auto",
    *,
    window: int = 7,
    season_length: int = 7,
    current_capacities: dict[str, int] | None = None,
    target_utilization: float = 0.85,
    safety_factor: float = 1.0,
) -> dict[str, Any]:
    """Forecast each resource series and optionally compare required capacity."""
    if method not in (*METHODS, "auto"):
        raise ValueError(f"Unknown method '{method}'. Choose auto or: {', '.join(METHODS)}.")
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 365:
        raise ValueError("Horizon must be an integer between 1 and 365.")
    if not observations:
        raise ValueError("At least one resource series is required.")
    grouped: dict[str, list[Observation]] = defaultdict(list)
    seen: set[tuple[date, str]] = set()
    for observation in observations:
        if type(observation.day) is not date:
            raise ValueError("Observation dates must be datetime.date values without a time.")
        if (
            not isinstance(observation.resource, str)
            or not observation.resource.strip()
            or len(observation.resource) > 120
            or not all(char.isprintable() for char in observation.resource)
        ):
            raise ValueError(
                "Resource names must be non-empty and at most 120 printable characters."
            )
        if isinstance(observation.demand, (bool, str, bytes)):
            raise ValueError("Demand values must be finite and non-negative numbers.")
        try:
            demand = float(observation.demand)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Demand values must be finite and non-negative numbers.") from exc
        if not math.isfinite(demand) or demand < 0:
            raise ValueError("Demand values must be finite and non-negative numbers.")
        key = (observation.day, observation.resource)
        if key in seen:
            raise ValueError("Duplicate date/resource observations are not allowed.")
        seen.add(key)
        grouped[observation.resource].append(
            Observation(observation.day, observation.resource, demand)
        )

    results: list[dict[str, Any]] = []
    for resource in sorted(grouped):
        rows = sorted(grouped[resource], key=lambda item: item.day)
        if len(rows) < 2:
            raise ValueError(f"Resource '{resource}' needs at least two observations.")
        for previous, current in zip(rows, rows[1:], strict=False):
            if (current.day - previous.day).days != 1:
                raise ValueError(
                    f"Resource '{resource}' must have consecutive daily dates; "
                    f"gap after {previous.day}."
                )
        history = [row.demand for row in rows]

        # Compare at the requested forecast lead time when enough history exists.
        # Short series use a one-day evaluation rather than an unstable tiny holdout.
        evaluation_horizon = horizon if len(history) >= horizon + 5 else 1
        evaluation_origins = min(7, len(history) - evaluation_horizon - 1)
        evaluation = (
            evaluate_methods(
                history,
                evaluation_origins,
                window=window,
                season_length=season_length,
                forecast_horizon=evaluation_horizon,
            )
            if evaluation_origins > 0
            else []
        )
        selected = evaluation[0]["method"] if method == "auto" and evaluation else method
        if method == "auto" and not evaluation:
            selected = "naive"
        predictions = forecast_values(
            history,
            horizon,
            str(selected),
            window=window,
            season_length=season_length,
        )
        last_day = rows[-1].day
        points = [
            {"date": (last_day + timedelta(days=step)).isoformat(), "prediction": value}
            for step, value in enumerate(predictions, start=1)
        ]
        results.append(
            {
                "resource": resource,
                "selected_method": selected,
                "history_points": len(rows),
                "last_observation_date": last_day.isoformat(),
                "evaluation_horizon_days": evaluation_horizon,
                "evaluation": evaluation,
                "forecast": points,
            }
        )

    capacity_plan = (
        build_capacity_plan(
            results,
            current_capacities,
            target_utilization=target_utilization,
            safety_factor=safety_factor,
        )
        if current_capacities is not None
        else []
    )
    return {
        "schema_version": "1.0",
        "data_granularity": "daily",
        "forecast_horizon_days": horizon,
        "requested_method": method,
        "series": results,
        "capacity_plan": capacity_plan,
        "notice": (
            "Operational planning estimates only. Validate data and forecasts with local teams; "
            "this tool does not provide clinical advice or patient-level predictions."
        ),
    }
