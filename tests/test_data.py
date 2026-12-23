from __future__ import annotations

import pytest

from heart_forecast.data import read_capacity_csv, read_demand_csv


def test_read_demand_csv_sorts_rows_by_resource_and_date(tmp_path) -> None:
    path = tmp_path / "demand.csv"
    path.write_text(
        "date,resource,demand\n2026-01-02,icu,12\n2026-01-01,icu,10\n"
        "2026-01-01,ward,40\n2026-01-02,ward,42\n",
        encoding="utf-8",
    )
    rows = read_demand_csv(path)
    assert [(row.resource, row.day.isoformat()) for row in rows] == [
        ("icu", "2026-01-01"),
        ("icu", "2026-01-02"),
        ("ward", "2026-01-01"),
        ("ward", "2026-01-02"),
    ]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("date,resource,demand\n2026-01-01,icu,1\n", "at least two"),
        ("date,resource,demand\n2026-01-01,icu,1\n2026-01-01,icu,2\n", "duplicate"),
        ("date,resource,demand\n2026-01-01,icu,1\n2026-01-03,icu,2\n", "consecutive"),
        ("date,resource,demand\n2026-01-01,icu,-1\n2026-01-02,icu,2\n", "non-negative"),
        ("date,resource,demand\n2026-01-01,icu,nan\n2026-01-02,icu,2\n", "finite"),
        ("day,resource,demand\n2026-01-01,icu,1\n", "must include"),
    ],
)
def test_invalid_demand_csv_is_rejected(tmp_path, body: str, message: str) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        read_demand_csv(path)


def test_capacity_csv_validates_integer_capacity(tmp_path) -> None:
    path = tmp_path / "capacity.csv"
    path.write_text("resource,capacity\nicu,12\nward,40\n", encoding="utf-8")
    assert read_capacity_csv(path) == {"icu": 12, "ward": 40}
    path.write_text("resource,capacity\nicu,1.5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="non-negative integer"):
        read_capacity_csv(path)
