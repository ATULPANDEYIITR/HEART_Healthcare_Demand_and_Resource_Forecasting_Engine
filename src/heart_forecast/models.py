"""Small, transparent forecasting baselines with no external dependencies."""

from __future__ import annotations

import math
from collections.abc import Sequence

METHODS = ("naive", "moving_average", "linear_trend", "seasonal_naive")


def _finite_non_negative(value: object, label: str) -> float:
    """Convert a numeric value and reject booleans, text, overflow, NaN, and infinity."""
    if isinstance(value, (bool, str, bytes)):
        raise ValueError(f"{label} must be a finite, non-negative number.")
    try:
        converted = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite, non-negative number.") from exc
    if not math.isfinite(converted) or converted < 0:
        raise ValueError(f"{label} must be a finite, non-negative number.")
    return converted


def _validate_history(history: Sequence[float]) -> list[float]:
    if len(history) < 2:
        raise ValueError("At least two observations are required for forecasting.")
    return [_finite_non_negative(value, "History values") for value in history]


def forecast_values(
    history: Sequence[float],
    horizon: int,
    method: str,
    *,
    window: int = 7,
    season_length: int = 7,
) -> list[float]:
    """Forecast a single equally spaced, non-negative numeric series.

    seasonal_naive repeats the most recent complete seasonal pattern.
    linear_trend uses ordinary least squares and clips negative demand to 0.
    """
    values = _validate_history(history)
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 365:
        raise ValueError("Horizon must be an integer between 1 and 365.")
    if method not in METHODS:
        raise ValueError(f"Unknown method '{method}'. Choose one of: {', '.join(METHODS)}.")
    if isinstance(window, bool) or not isinstance(window, int) or window < 1:
        raise ValueError("Moving-average window must be a positive integer.")
    if (
        isinstance(season_length, bool)
        or not isinstance(season_length, int)
        or season_length < 2
    ):
        raise ValueError("Season length must be an integer of at least 2.")

    if method == "naive":
        return [values[-1]] * horizon

    if method == "moving_average":
        recent = values[-min(window, len(values)) :]
        scale = max(recent)
        if scale == 0:
            level = 0.0
        else:
            normalized_mean = math.fsum(value / scale for value in recent) / len(recent)
            level = scale * normalized_mean
        return [level] * horizon

    if method == "linear_trend":
        count = len(values)
        scale = max(values)
        if scale == 0:
            return [0.0] * horizon
        normalized = [value / scale for value in values]
        mean_x = (count - 1) / 2
        mean_y = math.fsum(normalized) / count
        denominator = math.fsum((index - mean_x) ** 2 for index in range(count))
        numerator = math.fsum(
            (index - mean_x) * (value - mean_y)
            for index, value in enumerate(normalized)
        )
        slope = numerator / denominator
        intercept = mean_y - slope * mean_x
        predictions = [
            max(0.0, intercept + slope * (count + step)) * scale
            for step in range(horizon)
        ]
        if any(not math.isfinite(value) for value in predictions):
            raise ValueError("Linear-trend forecast exceeds the supported numeric range.")
        return predictions

    if len(values) < season_length:
        raise ValueError(
            f"Seasonal naive requires at least {season_length} observations."
        )
    pattern = values[-season_length:]
    return [pattern[step % season_length] for step in range(horizon)]


def error_metrics(
    actual: Sequence[float], predicted: Sequence[float]
) -> dict[str, float | int | None]:
    """Return MAE, RMSE, signed mean error, and WAPE.

    Positive mean_error indicates overforecasting; negative mean_error indicates
    underforecasting. WAPE is a percentage and is null when actual demand sums to 0.
    Scaled calculations reduce overflow risk for large finite demand values.
    """
    if len(actual) == 0 or len(actual) != len(predicted):
        raise ValueError("Actual and predicted values must have the same non-zero length.")
    actual_values = [_finite_non_negative(value, "Actual values") for value in actual]
    predicted_values = [
        _finite_non_negative(value, "Predicted values") for value in predicted
    ]
    errors = [
        forecast - observed
        for observed, forecast in zip(actual_values, predicted_values, strict=True)
    ]
    scale = max(
        max(actual_values, default=0.0),
        max((abs(error) for error in errors), default=0.0),
    )
    if scale == 0:
        return {
            "observations": len(errors),
            "mae": 0.0,
            "rmse": 0.0,
            "mean_error": 0.0,
            "wape_percent": None,
        }

    normalized_errors = [error / scale for error in errors]
    normalized_absolute = [abs(error) for error in normalized_errors]
    mean_absolute_error = math.fsum(normalized_absolute) / len(errors)
    mae = scale * mean_absolute_error
    rmse = scale * math.sqrt(
        math.fsum(error * error for error in normalized_errors) / len(errors)
    )
    mean_error = scale * (math.fsum(normalized_errors) / len(errors))
    normalized_actual = math.fsum(value / scale for value in actual_values)
    wape = (
        math.fsum(normalized_absolute) / normalized_actual * 100
        if normalized_actual
        else None
    )
    if not all(math.isfinite(value) for value in (mae, rmse, mean_error)):
        raise ValueError("Error metrics exceed the supported numeric range.")
    if wape is not None and not math.isfinite(wape):
        raise ValueError("WAPE exceeds the supported numeric range.")
    return {
        "observations": len(errors),
        "mae": mae,
        "rmse": rmse,
        "mean_error": mean_error,
        "wape_percent": wape,
    }


def evaluate_methods(
    history: Sequence[float],
    test_size: int = 7,
    *,
    window: int = 7,
    season_length: int = 7,
    forecast_horizon: int = 1,
) -> list[dict[str, float | int | str | None]]:
    """Compare methods using expanding-window forecasts at a requested lead time.

    Each historical origin trains on observations strictly before that origin.
    The metric compares the forecast at the requested horizon with its actual value.
    """
    values = _validate_history(history)
    if (
        isinstance(forecast_horizon, bool)
        or not isinstance(forecast_horizon, int)
        or not 1 <= forecast_horizon <= 365
    ):
        raise ValueError("Forecast horizon must be an integer between 1 and 365.")
    if isinstance(window, bool) or not isinstance(window, int) or window < 1:
        raise ValueError("Moving-average window must be a positive integer.")
    if (
        isinstance(season_length, bool)
        or not isinstance(season_length, int)
        or season_length < 2
    ):
        raise ValueError("Season length must be an integer of at least 2.")

    available_origins = len(values) - forecast_horizon - 1
    if available_origins < 1:
        raise ValueError(
            f"History must contain at least {forecast_horizon + 2} observations "
            "for this forecast horizon."
        )
    if (
        isinstance(test_size, bool)
        or not isinstance(test_size, int)
        or not 1 <= test_size <= available_origins
    ):
        raise ValueError(
            f"Test size must be an integer from 1 to {available_origins} "
            "for this forecast horizon."
        )

    results: list[dict[str, float | int | str | None]] = []
    start = len(values) - forecast_horizon - test_size + 1
    for method in METHODS:
        actual: list[float] = []
        predicted: list[float] = []
        try:
            for origin in range(start, start + test_size):
                prediction = forecast_values(
                    values[:origin],
                    forecast_horizon,
                    method,
                    window=window,
                    season_length=season_length,
                )[-1]
                actual.append(values[origin + forecast_horizon - 1])
                predicted.append(prediction)
        except ValueError:
            continue
        results.append({"method": method, **error_metrics(actual, predicted)})
    return sorted(
        results,
        key=lambda item: (
            float(item["mae"]), METHODS.index(str(item["method"]))
        ),
    )
