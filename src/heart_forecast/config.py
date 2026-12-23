"""Environment-based defaults for the command-line interface."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .models import METHODS


@dataclass(frozen=True, slots=True)
class Settings:
    default_horizon: int = 14
    default_method: str = "auto"

    @classmethod
    def from_env(cls) -> Settings:
        raw_horizon = os.getenv("HEART_FORECAST_DEFAULT_HORIZON", "14")
        try:
            horizon = int(raw_horizon)
        except ValueError as exc:
            raise ValueError("HEART_FORECAST_DEFAULT_HORIZON must be an integer.") from exc
        if not 1 <= horizon <= 365:
            raise ValueError("HEART_FORECAST_DEFAULT_HORIZON must be between 1 and 365.")
        method = os.getenv("HEART_FORECAST_DEFAULT_METHOD", "auto").strip()
        if method not in (*METHODS, "auto"):
            raise ValueError("HEART_FORECAST_DEFAULT_METHOD must be auto or a supported method.")
        return cls(default_horizon=horizon, default_method=method)
