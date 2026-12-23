from __future__ import annotations

import json

from heart_forecast.cli import main


def test_forecast_cli_writes_json_file(tmp_path) -> None:
    source = tmp_path / "demand.csv"
    source.write_text(
        "date,resource,demand\n2026-01-01,icu,10\n2026-01-02,icu,12\n2026-01-03,icu,11\n",
        encoding="utf-8",
    )
    output = tmp_path / "out" / "forecast.json"
    code = main(
        [
            "forecast",
            "--input",
            str(source),
            "--horizon",
            "2",
            "--method",
            "naive",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["series"][0]["forecast"][0]["prediction"] == 11


def test_evaluate_cli_supports_requested_horizon(capsys, tmp_path) -> None:
    source = tmp_path / "demand.csv"
    source.write_text(
        (
            "date,resource,demand\n2026-01-01,icu,10\n2026-01-02,icu,12\n"
            "2026-01-03,icu,11\n2026-01-04,icu,13\n"
        ),
        encoding="utf-8",
    )
    assert main(
        [
            "evaluate",
            "--input",
            str(source),
            "--test-size",
            "1",
            "--forecast-horizon",
            "2",
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["forecast_horizon_days"] == 2
    assert payload["series"][0]["resource"] == "icu"
    assert "mean_error" in payload["series"][0]["evaluation"][0]


def test_cli_reports_input_errors_without_traceback(capsys, tmp_path) -> None:
    source = tmp_path / "missing.csv"
    assert main(["forecast", "--input", str(source)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error:")


def test_cli_reports_capacity_overflow_without_traceback(capsys, tmp_path) -> None:
    source = tmp_path / "demand.csv"
    capacity = tmp_path / "capacity.csv"
    source.write_text(
        "date,resource,demand\n2026-01-01,icu,1e308\n2026-01-02,icu,1e308\n",
        encoding="utf-8",
    )
    capacity.write_text("resource,capacity\nicu,0\n", encoding="utf-8")
    code = main(
        [
            "forecast",
            "--input",
            str(source),
            "--capacity-file",
            str(capacity),
            "--horizon",
            "2",
            "--method",
            "naive",
            "--target-utilization",
            "0.5",
            "--safety-factor",
            "2",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "supported numeric range" in captured.err
    assert "Traceback" not in captured.err
