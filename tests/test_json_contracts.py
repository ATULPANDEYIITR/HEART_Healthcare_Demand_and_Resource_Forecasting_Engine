from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from heart_forecast.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _write_inputs(tmp_path: Path) -> tuple[Path, Path]:
    demand = tmp_path / "demand.csv"
    capacity = tmp_path / "capacity.csv"
    start = date(2026, 1, 1)
    rows = ["date,resource,demand"]
    for resource, baseline in (("icu_beds", 10), ("ward_beds", 30)):
        for offset in range(14):
            rows.append(
                f"{(start + timedelta(days=offset)).isoformat()},{resource},{baseline + offset % 4}"
            )
    demand.write_text("\n".join(rows) + "\n", encoding="utf-8")
    capacity.write_text(
        "resource,capacity\nicu_beds,18\nward_beds,45\n",
        encoding="utf-8",
    )
    return demand, capacity


def _assert_matches_schema(filename: str, payload: dict[str, object]) -> None:
    schema_path = ROOT / "schemas" / filename
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(payload), key=lambda error: list(error.path))
    assert not errors, "\n".join(error.message for error in errors)


def test_validate_command_reports_demand_and_capacity_coverage(tmp_path, capsys) -> None:
    demand, _ = _write_inputs(tmp_path)
    capacity = tmp_path / "partial-capacity.csv"
    capacity.write_text(
        "resource,capacity\nicu_beds,18\nunused_resource,4\n",
        encoding="utf-8",
    )

    assert main(
        [
            "validate",
            "--input",
            str(demand),
            "--capacity-file",
            str(capacity),
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    _assert_matches_schema("validation-output.schema.json", payload)

    assert payload["valid"] is True
    assert payload["demand"]["observation_count"] == 28
    assert payload["demand"]["resource_count"] == 2
    assert payload["demand"]["date_start"] == "2026-01-01"
    assert payload["demand"]["date_end"] == "2026-01-14"
    assert payload["capacity"]["matched_resource_count"] == 1
    assert payload["capacity"]["resources_without_capacity"] == ["ward_beds"]
    assert payload["capacity"]["capacity_resources_without_demand"] == ["unused_resource"]
    assert len(payload["warnings"]) == 2


def test_forecast_and_evaluate_cli_outputs_match_published_schemas(tmp_path, capsys) -> None:
    demand, capacity = _write_inputs(tmp_path)

    assert main(
        [
            "forecast",
            "--input",
            str(demand),
            "--capacity-file",
            str(capacity),
            "--horizon",
            "3",
            "--method",
            "auto",
        ]
    ) == 0
    forecast_payload = json.loads(capsys.readouterr().out)
    _assert_matches_schema("forecast-output.schema.json", forecast_payload)
    assert len(forecast_payload["series"]) == 2
    assert len(forecast_payload["capacity_plan"]) == 2

    assert main(
        [
            "evaluate",
            "--input",
            str(demand),
            "--test-size",
            "2",
            "--forecast-horizon",
            "2",
        ]
    ) == 0
    evaluation_payload = json.loads(capsys.readouterr().out)
    _assert_matches_schema("evaluation-output.schema.json", evaluation_payload)
    assert evaluation_payload["forecast_horizon_days"] == 2
    assert len(evaluation_payload["series"]) == 2

def test_validate_strict_capacity_returns_distinct_exit_code_and_json(tmp_path, capsys) -> None:
    demand, _ = _write_inputs(tmp_path)
    capacity = tmp_path / "partial-capacity.csv"
    capacity.write_text("resource,capacity\\nicu_beds,18\\n", encoding="utf-8")

    assert main(
        [
            "validate",
            "--input",
            str(demand),
            "--capacity-file",
            str(capacity),
            "--strict-capacity",
        ]
    ) == 3
    payload = json.loads(capsys.readouterr().out)
    _assert_matches_schema("validation-output.schema.json", payload)
    assert payload["valid"] is True
    assert payload["warnings"]
