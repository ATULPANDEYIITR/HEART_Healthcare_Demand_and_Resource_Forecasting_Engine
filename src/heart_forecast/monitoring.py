"""Post-forecast scoring and operational accuracy monitoring."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from .data import Observation
from .models import error_metrics


def _parse_iso_date(value: object, label: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be an ISO date in YYYY-MM-DD format.")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{label} must be an ISO date in YYYY-MM-DD format.") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"{label} must be an ISO date in YYYY-MM-DD format.")
    return parsed


def _read_forecast(path: str | Path) -> dict[str, dict[date, float]]:
    """Read the public forecast JSON format and validate fields used for scoring."""
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Forecast file is not valid JSON: {exc.msg}.") from exc

    if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
        raise ValueError("Forecast file must be a HEART schema_version 1.0 JSON object.")
    if payload.get("data_granularity") != "daily":
        raise ValueError("Only daily HEART forecast outputs can be scored.")
    series = payload.get("series")
    if not isinstance(series, list) or not series:
        raise ValueError("Forecast file must contain a non-empty series array.")

    forecasts: dict[str, dict[date, float]] = {}
    for index, item in enumerate(series, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Forecast series {index} must be an object.")
        resource = item.get("resource")
        if (
            not isinstance(resource, str)
            or not resource.strip()
            or len(resource) > 120
            or not all(char.isprintable() for char in resource)
        ):
            raise ValueError(f"Forecast series {index} has an invalid resource name.")
        if resource in forecasts:
            raise ValueError(f"Forecast file contains duplicate resource '{resource}'.")
        points = item.get("forecast")
        if not isinstance(points, list) or not points:
            raise ValueError(f"Forecast for '{resource}' must contain at least one point.")

        resource_forecast: dict[date, float] = {}
        for point_index, point in enumerate(points, start=1):
            if not isinstance(point, dict):
                raise ValueError(
                    f"Forecast point {point_index} for '{resource}' must be an object."
                )
            day = _parse_iso_date(point.get("date"), f"Forecast date for '{resource}'")
            raw_prediction = point.get("prediction")
            if isinstance(raw_prediction, bool) or not isinstance(raw_prediction, (int, float)):
                raise ValueError(
                    f"Forecast prediction for '{resource}' on {day} must be numeric."
                )
            try:
                prediction = float(raw_prediction)
            except (ValueError, OverflowError) as exc:
                raise ValueError(
                    f"Forecast prediction for '{resource}' on {day} is outside numeric range."
                ) from exc
            if not math.isfinite(prediction) or prediction < 0:
                raise ValueError(
                    f"Forecast prediction for '{resource}' on {day} must be finite and "
                    "non-negative."
                )
            if day in resource_forecast:
                raise ValueError(
                    f"Forecast contains duplicate date/resource pair ({day}, {resource})."
                )
            resource_forecast[day] = prediction
        forecasts[resource] = resource_forecast

    return forecasts


def score_forecast(
    forecast_path: str | Path,
    actual_observations: Sequence[Observation],
    *,
    max_mae: float | None = None,
    max_wape_percent: float | None = None,
    max_abs_bias: float | None = None,
) -> dict[str, Any]:
    """Compare saved daily predictions with later observations at matching dates.

    Unobserved forecast dates are kept visible as unscored coverage rather than
    being treated as zero demand. Actual dates outside the saved forecast are
    reported separately and excluded from forecast-error metrics.
    """
    forecasts = _read_forecast(forecast_path)
    if not actual_observations:
        raise ValueError("At least one actual observation is required for scoring.")

    actuals: dict[str, dict[date, float]] = {}
    for observation in actual_observations:
        if not isinstance(observation, Observation) or type(observation.day) is not date:
            raise ValueError("Actual observations must contain valid daily Observation records.")
        resource = observation.resource
        if (
            not isinstance(resource, str)
            or not resource.strip()
            or len(resource) > 120
            or not all(char.isprintable() for char in resource)
        ):
            raise ValueError("Actual observation resource names are invalid.")
        if isinstance(observation.demand, bool):
            raise ValueError("Actual demand must be finite and non-negative.")
        try:
            demand = float(observation.demand)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Actual demand must be finite and non-negative.") from exc
        if not math.isfinite(demand) or demand < 0:
            raise ValueError("Actual demand must be finite and non-negative.")
        resource_actuals = actuals.setdefault(resource, {})
        if observation.day in resource_actuals:
            raise ValueError(
                f"Actual data contains duplicate date/resource pair "
                f"({observation.day}, {resource})."
            )
        resource_actuals[observation.day] = demand

    scored_actual: list[float] = []
    scored_prediction: list[float] = []
    series_reports: list[dict[str, object]] = []
    total_forecast_points = 0
    total_matched_points = 0
    total_unmatched_actual_points = 0

    for resource, predictions in sorted(forecasts.items()):
        resource_actuals = actuals.get(resource, {})
        common_days = sorted(set(predictions) & set(resource_actuals))
        unmatched_forecast = len(predictions) - len(common_days)
        unmatched_actual = len(resource_actuals) - len(common_days)
        total_forecast_points += len(predictions)
        total_matched_points += len(common_days)
        total_unmatched_actual_points += unmatched_actual

        actual_values = [resource_actuals[day] for day in common_days]
        predicted_values = [predictions[day] for day in common_days]
        scored_actual.extend(actual_values)
        scored_prediction.extend(predicted_values)

        if common_days:
            metrics: dict[str, object] | None = error_metrics(actual_values, predicted_values)
            date_start: str | None = common_days[0].isoformat()
            date_end: str | None = common_days[-1].isoformat()
            status = (
                "scored"
                if unmatched_forecast == 0 and unmatched_actual == 0
                else "partially_scored"
            )
        else:
            metrics = None
            date_start = None
            date_end = None
            status = "awaiting_actuals"

        series_reports.append(
            {
                "resource": resource,
                "status": status,
                "forecast_point_count": len(predictions),
                "matched_point_count": len(common_days),
                "unmatched_forecast_point_count": unmatched_forecast,
                "actual_point_count": len(resource_actuals),
                "actual_points_without_forecast": unmatched_actual,
                "scored_date_start": date_start,
                "scored_date_end": date_end,
                "metrics": metrics,
            }
        )

    if total_matched_points == 0:
        raise ValueError(
            "No forecast dates match the supplied actual observations by resource and date."
        )

    actual_resources_without_forecast = sorted(set(actuals) - set(forecasts))
    total_unmatched_actual_points += sum(
        len(actuals[resource]) for resource in actual_resources_without_forecast
    )

    thresholds = {
        "max_mae": max_mae,
        "max_wape_percent": max_wape_percent,
        "max_abs_bias": max_abs_bias,
    }
    for name, threshold in thresholds.items():
        if threshold is not None and (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not math.isfinite(float(threshold))
            or threshold < 0
        ):
            raise ValueError(f"{name} must be a finite non-negative number.")

    configured = any(value is not None for value in thresholds.values())
    evaluated_scopes: list[str] = []
    breaches: list[dict[str, object]] = []
    scoped_metrics: list[tuple[str, dict[str, object]]] = []
    unscored_resources: list[str] = []
    for report in series_reports:
        metrics = report["metrics"]
        if isinstance(metrics, dict):
            scoped_metrics.append((f"resource:{report['resource']}", metrics))
        else:
            unscored_resources.append(str(report["resource"]))
    overall_metrics = error_metrics(scored_actual, scored_prediction)
    scoped_metrics.append(("overall", overall_metrics))

    metric_thresholds = (
        ("mae", max_mae, "mae"),
        ("wape_percent", max_wape_percent, "wape_percent"),
        ("mean_error", max_abs_bias, "mean_error"),
    )
    for scope, metrics in scoped_metrics:
        evaluated_scopes.append(scope)
        for metric_name, threshold, metric_key in metric_thresholds:
            if threshold is None:
                continue
            observed_value = metrics[metric_key]
            if observed_value is None:
                breaches.append(
                    {
                        "scope": scope,
                        "metric": metric_name,
                        "threshold": threshold,
                        "observed": None,
                        "reason": "not_evaluable",
                    }
                )
                continue
            comparison_value = (
                abs(float(observed_value)) if metric_key == "mean_error" else float(observed_value)
            )
            if comparison_value > threshold:
                breaches.append(
                    {
                        "scope": scope,
                        "metric": metric_name,
                        "threshold": threshold,
                        "observed": comparison_value,
                        "reason": "exceeded",
                    }
                )

    if not configured:
        gate_status = "not_configured"
    elif any(item["reason"] == "exceeded" for item in breaches):
        gate_status = "failed"
    elif breaches:
        gate_status = "not_evaluable"
    else:
        gate_status = "passed"

    quality_gate = {
        "status": gate_status,
        "thresholds": thresholds,
        "evaluated_scopes": evaluated_scopes,
        "unscored_resources": unscored_resources,
        "breaches": breaches,
    }

    return {
        "schema_version": "1.0",
        "forecast_schema_version": "1.0",
        "actual_observation_count": sum(len(rows) for rows in actuals.values()),
        "actual_resources_without_forecast": actual_resources_without_forecast,
        "series": series_reports,
        "overall": {
            "forecast_point_count": total_forecast_points,
            "matched_point_count": total_matched_points,
            "unmatched_forecast_point_count": total_forecast_points - total_matched_points,
            "actual_points_without_forecast": total_unmatched_actual_points,
            "metrics": overall_metrics,
        },
        "quality_gate": quality_gate,
        "notice": (
            "Metrics use only exact resource/date matches. Unobserved forecast dates are not "
            "treated as zero. Scores describe this realized period and do not guarantee future "
            "forecast performance or establish operational suitability."
        ),
    }
