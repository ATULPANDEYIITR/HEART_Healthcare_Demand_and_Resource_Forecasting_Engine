from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from heart_forecast.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _write_forecast_and_actuals(tmp_path: Path) -> tuple[Path, Path]:
    forecast_path = tmp_path / "forecast.json"
    forecast = {
        "schema_version": "1.0",
        "data_granularity": "daily",
        "series": [
            {
                "resource": "icu_beds",
                "forecast": [
                    {"date": "2026-01-15", "prediction": 10},
                    {"date": "2026-01-16", "prediction": 13},
                    {"date": "2026-01-17", "prediction": 14},
                ],
            },
            {
                "resource": "ward_beds",
                "forecast": [
                    {"date": "2026-01-15", "prediction": 30},
                    {"date": "2026-01-16", "prediction": 31},
                    {"date": "2026-01-17", "prediction": 32},
                ],
            },
        ],
    }
    forecast_path.write_text(json.dumps(forecast), encoding="utf-8")

    actual_path = tmp_path / "actual.csv"
    actual_path.write_text(
        "date,resource,demand\n"
        "2026-01-15,icu_beds,12\n"
        "2026-01-16,icu_beds,13\n"
        "2026-01-15,unmapped_resource,4\n"
        "2026-01-16,unmapped_resource,5\n",
        encoding="utf-8",
    )
    return forecast_path, actual_path


def _assert_score_schema(payload: dict[str, object]) -> None:
    schema = json.loads(
        (ROOT / "schemas" / "score-output.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(payload), key=lambda error: list(error.path))
    assert not errors, "\n".join(error.message for error in errors)


def test_score_command_reports_accuracy_and_unmatched_coverage(tmp_path, capsys) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    _assert_score_schema(payload)

    assert payload["actual_observation_count"] == 4
    assert payload["actual_resources_without_forecast"] == ["unmapped_resource"]
    assert payload["overall"]["matched_point_count"] == 2
    assert payload["overall"]["unmatched_forecast_point_count"] == 4
    assert payload["overall"]["actual_points_without_forecast"] == 2
    assert payload["overall"]["metrics"]["mae"] == pytest.approx(1)
    assert payload["overall"]["metrics"]["mean_error"] == pytest.approx(-1)
    assert payload["series"][0]["status"] == "partially_scored"
    assert payload["series"][1]["status"] == "awaiting_actuals"
    assert payload["series"][1]["metrics"] is None


def test_score_command_rejects_no_matching_resource_dates(tmp_path, capsys) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)
    actual_path.write_text(
        "date,resource,demand\n2026-02-01,unmapped_resource,4\n"
        "2026-02-02,unmapped_resource,5\n",
        encoding="utf-8",
    )

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
        ]
    ) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "No forecast dates match" in captured.err
    assert "Traceback" not in captured.err


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda data: data.update(schema_version="2.0"), "schema_version 1.0"),
        (
            lambda data: data["series"][0]["forecast"].append(
                {"date": "2026-01-15", "prediction": 1}
            ),
            "duplicate date/resource",
        ),
        (
            lambda data: data["series"][0]["forecast"][0].update(prediction=float("nan")),
            "finite and non-negative",
        ),
        (
            lambda data: data["series"][0]["forecast"][0].update(date="2026-1-15"),
            "YYYY-MM-DD",
        ),
    ],
)
def test_score_rejects_invalid_saved_forecast(
    tmp_path, capsys, edit, message: str
) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)
    forecast = json.loads(forecast_path.read_text(encoding="utf-8"))
    edit(forecast)
    forecast_path.write_text(json.dumps(forecast), encoding="utf-8")

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
        ]
    ) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err



def test_score_accepts_a_single_sparse_actual_observation(tmp_path, capsys) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)
    actual_path.write_text(
        "date,resource,demand\n2026-01-16,icu_beds,13\n",
        encoding="utf-8",
    )

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    _assert_score_schema(payload)
    assert payload["actual_observation_count"] == 1
    assert payload["overall"]["matched_point_count"] == 1
    assert payload["overall"]["metrics"]["mae"] == 0
    assert payload["series"][0]["status"] == "partially_scored"
    assert payload["series"][1]["status"] == "awaiting_actuals"


def test_score_quality_gate_fails_and_preserves_report(tmp_path, capsys) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
            "--max-mae",
            "0.5",
            "--max-abs-bias",
            "0.5",
        ]
    ) == 4
    payload = json.loads(capsys.readouterr().out)
    _assert_score_schema(payload)
    assert payload["quality_gate"]["status"] == "failed"
    assert payload["quality_gate"]["thresholds"]["max_mae"] == 0.5
    assert payload["quality_gate"]["thresholds"]["max_abs_bias"] == 0.5
    assert payload["quality_gate"]["breaches"]


def test_score_quality_gate_passes_when_thresholds_are_met(tmp_path, capsys) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
            "--max-mae",
            "1",
            "--max-wape-percent",
            "8",
            "--max-abs-bias",
            "1",
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    _assert_score_schema(payload)
    assert payload["quality_gate"]["status"] == "passed"
    assert payload["quality_gate"]["breaches"] == []


def test_score_quality_gate_fails_closed_when_wape_is_undefined(tmp_path, capsys) -> None:
    forecast_path, actual_path = _write_forecast_and_actuals(tmp_path)
    actual_path.write_text(
        "date,resource,demand\n"
        "2026-01-15,icu_beds,0\n"
        "2026-01-16,icu_beds,0\n",
        encoding="utf-8",
    )

    assert main(
        [
            "score",
            "--forecast",
            str(forecast_path),
            "--actual-input",
            str(actual_path),
            "--max-wape-percent",
            "20",
        ]
    ) == 5
    payload = json.loads(capsys.readouterr().out)
    _assert_score_schema(payload)
    assert payload["quality_gate"]["status"] == "not_evaluable"
    assert any(
        item["reason"] == "not_evaluable"
        for item in payload["quality_gate"]["breaches"]
    )
