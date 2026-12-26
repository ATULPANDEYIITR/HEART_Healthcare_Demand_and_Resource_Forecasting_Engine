"""Command-line interface for forecasting and chronological backtesting."""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .config import Settings
from .data import Observation, read_actuals_csv, read_capacity_csv, read_demand_csv
from .forecast import run_forecast
from .models import METHODS, evaluate_methods
from .monitoring import score_forecast


def _bounded_int(minimum: int, maximum: int):
    def parse(value: str) -> int:
        try:
            parsed = int(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("must be an integer") from exc
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"must be between {minimum} and {maximum}")
        return parsed

    return parse


def _positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be numeric") from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return parsed


def _non_negative_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be numeric") from exc
    if not math.isfinite(parsed) or parsed < 0:
        raise argparse.ArgumentTypeError("must be a finite non-negative number")
    return parsed


def _write_json(payload: object, output: str | None) -> None:
    serialized = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if output is None or output == "-":
        sys.stdout.write(serialized)
        return
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            newline="\n",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_name = handle.name
            handle.write(serialized)
            handle.flush()
        Path(temporary_name).replace(destination)
    finally:
        if temporary_name and Path(temporary_name).exists():
            Path(temporary_name).unlink()


def _build_validation_report(
    observations: Sequence[Observation],
    capacities: dict[str, int] | None,
) -> dict[str, object]:
    """Summarize validated input coverage and make capacity mismatches explicit."""
    grouped: dict[str, list[Observation]] = {}
    for observation in observations:
        grouped.setdefault(observation.resource, []).append(observation)

    resources = []
    for resource, rows in sorted(grouped.items()):
        rows.sort(key=lambda item: item.day)
        resources.append(
            {
                "resource": resource,
                "observation_count": len(rows),
                "first_observation_date": rows[0].day.isoformat(),
                "last_observation_date": rows[-1].day.isoformat(),
            }
        )

    demand_resources = set(grouped)
    warnings: list[str] = []
    capacity_report: dict[str, object] | None = None
    if capacities is not None:
        capacity_resources = set(capacities)
        resources_without_capacity = sorted(demand_resources - capacity_resources)
        capacity_resources_without_demand = sorted(capacity_resources - demand_resources)
        capacity_report = {
            "capacity_row_count": len(capacities),
            "matched_resource_count": len(demand_resources & capacity_resources),
            "resources_without_capacity": resources_without_capacity,
            "capacity_resources_without_demand": capacity_resources_without_demand,
        }
        if resources_without_capacity:
            warnings.append(
                "Demand resources without capacity rows: "
                + ", ".join(resources_without_capacity)
            )
        if capacity_resources_without_demand:
            warnings.append(
                "Capacity rows without demand series: "
                + ", ".join(capacity_resources_without_demand)
            )

    return {
        "schema_version": "1.0",
        "valid": True,
        "demand": {
            "observation_count": len(observations),
            "resource_count": len(resources),
            "date_start": min(item.day for item in observations).isoformat(),
            "date_end": max(item.day for item in observations).isoformat(),
            "resources": resources,
        },
        "capacity": capacity_report,
        "warnings": warnings,
        "notice": (
            "Validation confirms CSV structure and daily continuity only. It does not "
            "establish data accuracy, forecast suitability, or operational readiness."
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="heart-forecast",
        description="Forecast daily healthcare operational demand from aggregated CSV data.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser(
        "validate", help="validate demand and optional capacity CSVs without forecasting"
    )
    validate.add_argument("--input", required=True, help="CSV with date,resource,demand columns")
    validate.add_argument("--capacity-file", help="optional CSV with resource,capacity columns")
    validate.add_argument(
        "--strict-capacity",
        action="store_true",
        help="return exit code 3 when supplied capacity rows do not cover demand resources exactly",
    )
    validate.add_argument("--output", help="JSON output path, or - for stdout")

    forecast = commands.add_parser("forecast", help="forecast one or more resource series")
    forecast.add_argument("--input", required=True, help="CSV with date,resource,demand columns")
    forecast.add_argument("--horizon", type=_bounded_int(1, 365), help="forecast days (1-365)")
    forecast.add_argument("--method", choices=("auto", *METHODS), help="forecasting baseline")
    forecast.add_argument(
        "--window", type=_bounded_int(1, 365), default=7, help="moving-average window"
    )
    forecast.add_argument(
        "--season-length", type=_bounded_int(2, 365), default=7, help="season length in days"
    )
    forecast.add_argument("--capacity-file", help="optional CSV with resource,capacity columns")
    forecast.add_argument("--target-utilization", type=_positive_float, default=0.85)
    forecast.add_argument("--safety-factor", type=_positive_float, default=1.0)
    forecast.add_argument("--output", help="JSON output path, or - for stdout")

    evaluate = commands.add_parser(
        "evaluate", help="backtest candidate models on held-out recent days"
    )
    evaluate.add_argument("--input", required=True, help="CSV with date,resource,demand columns")
    evaluate.add_argument(
        "--test-size", type=_bounded_int(1, 364), default=7, help="historical forecast origins"
    )
    evaluate.add_argument(
        "--forecast-horizon",
        type=_bounded_int(1, 365),
        default=1,
        help="days ahead to evaluate at each historical origin",
    )
    evaluate.add_argument("--window", type=_bounded_int(1, 365), default=7)
    evaluate.add_argument("--season-length", type=_bounded_int(2, 365), default=7)
    evaluate.add_argument("--output", help="JSON output path, or - for stdout")

    score = commands.add_parser(
        "score", help="score a saved forecast against later actual observations"
    )
    score.add_argument("--forecast", required=True, help="saved HEART forecast JSON file")
    score.add_argument(
        "--actual-input",
        required=True,
        help="CSV with date,resource,demand columns for realized observations",
    )
    score.add_argument(
        "--max-mae",
        type=_non_negative_float,
        help="fail the quality gate when any scored resource or overall MAE exceeds this limit",
    )
    score.add_argument(
        "--max-wape-percent",
        type=_non_negative_float,
        help="fail the quality gate when WAPE exceeds this percentage limit",
    )
    score.add_argument(
        "--max-abs-bias",
        type=_non_negative_float,
        help="fail the quality gate when absolute mean error exceeds this limit",
    )
    score.add_argument("--output", help="JSON output path, or - for stdout")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "score":
            actual_observations = read_actuals_csv(args.actual_input)
            payload = score_forecast(
                args.forecast,
                actual_observations,
                max_mae=args.max_mae,
                max_wape_percent=args.max_wape_percent,
                max_abs_bias=args.max_abs_bias,
            )
            _write_json(payload, args.output)
            gate_status = payload["quality_gate"]["status"]
            if gate_status == "failed":
                return 4
            if gate_status == "not_evaluable":
                return 5
            return 0

        observations = read_demand_csv(args.input)
        if args.command == "validate":
            capacities = read_capacity_csv(args.capacity_file) if args.capacity_file else None
            payload = _build_validation_report(observations, capacities)
        elif args.command == "forecast":
            settings = (
                Settings.from_env()
                if args.horizon is None or args.method is None
                else Settings()
            )
            capacities = read_capacity_csv(args.capacity_file) if args.capacity_file else None
            payload = run_forecast(
                observations,
                args.horizon or settings.default_horizon,
                args.method or settings.default_method,
                window=args.window,
                season_length=args.season_length,
                current_capacities=capacities,
                target_utilization=args.target_utilization,
                safety_factor=args.safety_factor,
            )
        else:
            groups: dict[str, list[float]] = {}
            for observation in observations:
                groups.setdefault(observation.resource, []).append(observation.demand)
            payload = {
                "schema_version": "1.0",
                "test_size_origins": args.test_size,
                "forecast_horizon_days": args.forecast_horizon,
                "series": [
                    {
                        "resource": resource,
                        "evaluation": evaluate_methods(
                            values,
                            args.test_size,
                            window=args.window,
                            season_length=args.season_length,
                            forecast_horizon=args.forecast_horizon,
                        ),
                    }
                    for resource, values in sorted(groups.items())
                ],
                "notice": (
                    "Backtest metrics are historical diagnostics, not guarantees "
                    "of future performance."
                ),
            }
        _write_json(payload, args.output)
        if args.command == "validate" and args.strict_capacity and payload["warnings"]:
            return 3
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
