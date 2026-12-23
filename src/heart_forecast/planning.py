"""Transparent capacity sizing calculations for operational planning."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def _finite_float(value: object, label: str) -> float:
    if isinstance(value, (bool, str, bytes)):
        raise ValueError(f"{label} must be a finite number.")
    try:
        converted = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite number.") from exc
    if not math.isfinite(converted):
        raise ValueError(f"{label} must be a finite number.")
    return converted


def build_capacity_plan(
    forecast_series: Sequence[Mapping[str, object]],
    current_capacities: Mapping[str, int],
    *,
    target_utilization: float = 0.85,
    safety_factor: float = 1.0,
) -> list[dict[str, object]]:
    """Estimate capacity needed to cover forecast peak at a target utilization."""
    utilization = _finite_float(target_utilization, "Target utilization")
    factor = _finite_float(safety_factor, "Safety factor")
    if not 0 < utilization <= 1:
        raise ValueError("Target utilization must be greater than 0 and at most 1.")
    if factor < 1:
        raise ValueError("Safety factor must be at least 1.")
    if not isinstance(current_capacities, Mapping):
        raise ValueError("Current capacities must be a resource-to-integer mapping.")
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
    seen_resources: set[str] = set()
    for series in forecast_series:
        if not isinstance(series, Mapping):
            raise ValueError("Each forecast series must be a mapping.")
        resource = series.get("resource")
        if not isinstance(resource, str) or not resource.strip():
            raise ValueError("Forecast resource names must be non-empty strings.")
        if resource in seen_resources:
            raise ValueError(f"Duplicate forecast series for resource '{resource}'.")
        seen_resources.add(resource)
        if resource not in current_capacities:
            continue

        points = series.get("forecast")
        if not isinstance(points, list) or not points:
            raise ValueError(f"Forecast for '{resource}' is empty.")
        predictions: list[float] = []
        for point in points:
            if not isinstance(point, Mapping) or "prediction" not in point:
                raise ValueError(f"Forecast for '{resource}' contains a malformed point.")
            prediction = _finite_float(point["prediction"], "Forecast prediction")
            if prediction < 0:
                raise ValueError(f"Forecast for '{resource}' contains a negative prediction.")
            predictions.append(prediction)

        peak = max(predictions)
        required_value = (peak / utilization) * factor
        if not math.isfinite(required_value):
            raise ValueError(
                f"Required capacity for '{resource}' exceeds the supported numeric range."
            )
        required = math.ceil(required_value)
        current = current_capacities[resource]
        gap = max(0, required - current)
        plans.append(
            {
                "resource": resource,
                "peak_forecast_demand": peak,
                "target_utilization": utilization,
                "safety_factor": factor,
                "estimated_required_capacity": required,
                "current_capacity": current,
                "additional_capacity_needed": gap,
                "status": "capacity_gap" if gap else "within_capacity",
            }
        )
    return plans
