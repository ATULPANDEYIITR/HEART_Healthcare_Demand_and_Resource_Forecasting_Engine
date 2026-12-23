"""Small, transparent forecasting baselines with no external dependencies."""

from __future__ import annotations

import math
from collections.abc import Sequence

METHODS = ("naive", "moving_average", "linear_trend", "seasonal_naive")


def _validate_history(history: Sequence[float]) -> list[float]:
    if len(history) < 2:
        raise ValueError("At least two observations are required for forecasting.")
    values = [float(value) for value in history]
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("History values must be finite, non-negative numbers.")
    return values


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
        level = sum(recent) / len(recent)
        return [level] * horizon

    if method == "linear_trend":
        count = len(values)
        mean_x = (count - 1) / 2
        mean_y = sum(values) / count
        denominator = sum((index - mean_x) ** 2 for index in range(count))
        slope = sum(
            (index - mean_x) * (value - mean_y)
            for index, value in enumerate(values)
        ) / denominator
        intercept = mean_y - slope * mean_x
        return [max(0.0, intercept + slope * (count + step)) for step in range(horizon)]

    if len(values) < season_length:
        raise ValueError(
            f"Seasonal naive requires at least {season_length} observations."
        )
    pattern = values[-season_length:]
    return [pattern[step % season_length] for step in range(horizon)]


def error_metrics(
    actual: Sequence[float], predicted: Sequence[float]
) -> dict[str, float | int | None]:
    """Return MAE, RMSE and WAPE (as a percentage; null if actuals sum to 0)."""
    if not actual or len(actual) != len(predicted):
        raise ValueError("Actual and predicted values must have the same non-zero length.")
    if any(not math.isfinite(float(value)) or float(value) < 0 for value in (*actual, *predicted)):
        raise ValueError("Metric inputs must be finite and non-negative.")
    errors = [
        float(forecast) - float(observed)
        for observed, forecast in zip(actual, predicted, strict=True)
    ]
    absolute = [abs(error) for error in errors]
    mae = sum(absolute) / len(errors)
    rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
    denominator = sum(float(value) for value in actual)
    wape = (sum(absolute) / denominator * 100) if denominator else None
    return {"observations": len(errors), "mae": mae, "rmse": rmse, "wape_percent": wape}


def evaluate_methods(
    history: Sequence[float],
    test_size: int = 7,
    *,
    window: int = 7,
    season_length: int = 7,
) -> list[dict[str, float | int | str | None]]:
    """Evaluate baselines with expanding-window, one-step-ahead backtesting."""
    values = _validate_history(history)
    if (
        isinstance(test_size, bool)
        or not isinstance(test_size, int)
        or not 1 <= test_size < len(values)
    ):
        raise ValueError("Test size must be an integer from 1 to series length minus 1.")

    results: list[dict[str, float | int | str | None]] = []
    start = len(values) - test_size
    for method in METHODS:
        actual: list[float] = []
        predicted: list[float] = []
        try:
            for index in range(start, len(values)):
                prediction = forecast_values(
                    values[:index], 1, method, window=window, season_length=season_length
                )[0]
                actual.append(values[index])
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
