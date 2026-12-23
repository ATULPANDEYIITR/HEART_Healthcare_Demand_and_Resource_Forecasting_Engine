from __future__ import annotations

import pytest

from heart_forecast.data import read_capacity_csv, read_demand_csv


def test_read_demand_csv_sorts_rows_by_resource_and_date(tmp_path) -> None:
    path = tmp_path / "demand.csv"
    path.write_text(
        "date,resource,demand
2026-01-02,icu,12
2026-01-01,icu,10
"
        "2026-01-01,ward,40
2026-01-02,ward,42
",
        encoding="utf-8",
    )
    rows = read_demand_csv(path)
    assert [(row.resource, row.day.isoformat()) for row in rows] == [
        ("icu", "2026-01-01"), ("icu", "2026-01-02"),
        ("ward", "2026-01-01"), ("ward", "2026-01-02"),
    ]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("date,resource,demand
2026-01-01,icu,1
", "at least two"),
        ("date,resource,demand
2026-01-01,icu,1
2026-01-01,icu,2
", "duplicate"),
        ("date,resource,demand
2026-01-01,icu,1
2026-01-03,icu,2
", "consecutive"),
        ("date,resource,demand
2026-01-01,icu,-1
2026-01-02,icu,2
", "non-negative"),
        ("date,resource,demand
2026-01-01,icu,nan
2026-01-02,icu,2
", "finite"),
        ("day,resource,demand
2026-01-01,icu,1
", "must include"),
    ],
)
def test_invalid_demand_csv_is_rejected(tmp_path, body: str, message: str) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        read_demand_csv(path)


def test_capacity_csv_validates_integer_capacity(tmp_path) -> None:
    path = tmp_path / "capacity.csv"
    path.write_text("resource,capacity
icu,12
ward,40
", encoding="utf-8")
    assert read_capacity_csv(path) == {"icu": 12, "ward": 40}
    path.write_text("resource,capacity
icu,1.5
", encoding="utf-8")
    with pytest.raises(ValueError, match="non-negative integer"):
        read_capacity_csv(path)
