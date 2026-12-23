"""Transparent capacity sizing calculations for operational planning."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def build_capacity_plan(
    forecast_series: Sequence[Mapping[str, object]],
    current_capacities: Mapping[str, int],
    *,
    target_utilization: float = 0.85,
    safety_factor: float = 1.0,
) -> list[dict[str, object]]:
    """Estimate capacity needed to cover forecast peak at a target utilization."""
    if isinstance(target_utilization, bool) or not math.isfinite(target_utilization):
        raise ValueError("Target utilization must be a finite number greater than 0 and at most 1.")
    if not 0 < target_utilization <= 1:
        raise ValueError("Target utilization must be greater than 0 and at most 1.")
    if isinstance(safety_factor, bool) or not math.isfinite(safety_factor) or safety_factor < 1:
        raise ValueError("Safety factor must be a finite number of at least 1.")
    for resource, capacity in current_capacities.items():
        if (
            not isinstance(resource, str)
            or not resource.strip()
            or isinstance(capacity, bool)
            or not isinstance(capacity, int)
            or capacity < 0
        ):
            raise ValueError("Current capacities must map resource names to non-negative integers.")

    plans: list[dict[str, object]] = []
    for series in forecast_series:
        resource = str(series["resource"])
        if resource not in current_capacities:
            continue
        points = series.get("forecast")
        if not isinstance(points, list) or not points:
            raise ValueError(f"Forecast for '{resource}' is empty.")
        values = [float(point["prediction"]) for point in points]
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise ValueError(f"Forecast for '{resource}' contains invalid predictions.")
        peak = max(values)
        required = math.ceil(peak * safety_factor / target_utilization)
        current = current_capacities[resource]
        gap = max(0, required - current)
        plans.append(
            {
                "resource": resource,
                "peak_forecast_demand": peak,
                "target_utilization": target_utilization,
                "safety_factor": safety_factor,
                "estimated_required_capacity": required,
                "current_capacity": current,
                "additional_capacity_needed": gap,
                "status": "capacity_gap" if gap else "within_capacity",
            }
        )
    return plans
