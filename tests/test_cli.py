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


def test_evaluate_cli_prints_json(capsys, tmp_path) -> None:
    source = tmp_path / "demand.csv"
    source.write_text(
        (
            "date,resource,demand\n2026-01-01,icu,10\n2026-01-02,icu,12\n"
            "2026-01-03,icu,11\n2026-01-04,icu,13\n"
        ),
        encoding="utf-8",
    )
    assert main(["evaluate", "--input", str(source), "--test-size", "1"]) == 0
    assert json.loads(capsys.readouterr().out)["series"][0]["resource"] == "icu"


def test_cli_reports_input_errors_without_traceback(capsys, tmp_path) -> None:
    source = tmp_path / "missing.csv"
    assert main(["forecast", "--input", str(source)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error:")
