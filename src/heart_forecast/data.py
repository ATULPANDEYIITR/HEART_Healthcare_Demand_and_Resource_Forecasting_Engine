"""CSV loading and validation for demand observations and resource capacity."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Observation:
    day: date
    resource: str
    demand: float


def _read_observations_csv(
    path: str | Path,
    *,
    label: str,
    require_consecutive_days: bool,
) -> list[Observation]:
    """Read strict daily observations, optionally enforcing training continuity."""
    observations: list[Observation] = []
    seen: set[tuple[date, str]] = set()
    required = {"date", "resource", "demand"}
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if (
                not reader.fieldnames
                or len(reader.fieldnames) != len(set(reader.fieldnames))
                or not required.issubset(set(reader.fieldnames))
            ):
                raise ValueError(
                    f"{label} CSV must include unique date, resource, and demand columns."
                )
            for line_number, row in enumerate(reader, start=2):
                if None in row or any(row.get(key) is None for key in required):
                    raise ValueError(f"Line {line_number}: malformed or incomplete CSV row.")
                date_text = row["date"].strip()
                resource = row["resource"].strip()
                if not date_text or not resource:
                    raise ValueError(f"Line {line_number}: date and resource are required.")
                if len(resource) > 120 or not all(char.isprintable() for char in resource):
                    raise ValueError(
                        f"Line {line_number}: resource must be at most 120 printable characters."
                    )
                try:
                    day = date.fromisoformat(date_text)
                except ValueError as exc:
                    raise ValueError(
                        f"Line {line_number}: date must use YYYY-MM-DD format."
                    ) from exc
                if day.isoformat() != date_text:
                    raise ValueError(f"Line {line_number}: date must use YYYY-MM-DD format.")
                try:
                    demand = float(row["demand"].strip())
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"Line {line_number}: demand must be numeric.") from exc
                if not math.isfinite(demand) or demand < 0:
                    raise ValueError(f"Line {line_number}: demand must be finite and non-negative.")
                key = (day, resource)
                if key in seen:
                    raise ValueError(
                        f"Line {line_number}: duplicate date/resource pair ({day}, {resource})."
                    )
                seen.add(key)
                observations.append(Observation(day=day, resource=resource, demand=demand))
    except csv.Error as exc:
        raise ValueError(f"Unable to parse {label.lower()} CSV: {exc}") from exc

    if not observations:
        raise ValueError(f"{label} CSV contains no observations.")
    if require_consecutive_days:
        grouped: dict[str, list[Observation]] = defaultdict(list)
        for observation in observations:
            grouped[observation.resource].append(observation)
        for resource, rows in grouped.items():
            rows.sort(key=lambda item: item.day)
            if len(rows) < 2:
                raise ValueError(f"Resource '{resource}' needs at least two daily observations.")
            for previous, current in zip(rows, rows[1:], strict=False):
                if (current.day - previous.day).days != 1:
                    raise ValueError(
                        f"Resource '{resource}' must have consecutive daily dates; "
                        f"gap after {previous.day}."
                    )
    return sorted(observations, key=lambda item: (item.resource, item.day))


def read_demand_csv(path: str | Path) -> list[Observation]:
    """Load forecasting input and require at least two consecutive days per resource."""
    return _read_observations_csv(path, label="Demand", require_consecutive_days=True)


def read_actuals_csv(path: str | Path) -> list[Observation]:
    """Load realized observations for scoring without imposing training continuity.

    Actuals may contain one observation per resource or gaps between reported days.
    Date/resource duplicates and all numeric, date, and resource validation still apply.
    """
    return _read_observations_csv(path, label="Actual demand", require_consecutive_days=False)


def read_capacity_csv(path: str | Path) -> dict[str, int]:
    """Load optional current capacities from resource and capacity columns."""
    capacities: dict[str, int] = {}
    try:
        with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {"resource", "capacity"}
            if (
                not reader.fieldnames
                or len(reader.fieldnames) != len(set(reader.fieldnames))
                or not required.issubset(set(reader.fieldnames))
            ):
                raise ValueError(
                    "Capacity CSV must include unique resource and capacity columns."
                )
            for line_number, row in enumerate(reader, start=2):
                if None in row or any(row.get(key) is None for key in required):
                    raise ValueError(f"Line {line_number}: malformed or incomplete capacity row.")
                resource = row["resource"].strip()
                if (
                    not resource
                    or len(resource) > 120
                    or not all(char.isprintable() for char in resource)
                ):
                    raise ValueError(
                        f"Line {line_number}: resource must be non-empty and "
                        "at most 120 characters."
                    )
                try:
                    capacity = int(row["capacity"].strip())
                except (TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Line {line_number}: capacity must be a non-negative integer."
                    ) from exc
                if capacity < 0 or str(capacity) != row["capacity"].strip():
                    raise ValueError(
                        f"Line {line_number}: capacity must be a non-negative integer."
                    )
                if resource in capacities:
                    raise ValueError(
                        f"Line {line_number}: duplicate capacity for resource '{resource}'."
                    )
                capacities[resource] = capacity
    except csv.Error as exc:
        raise ValueError(f"Unable to parse capacity CSV: {exc}") from exc
    if not capacities:
        raise ValueError("Capacity CSV contains no capacity rows.")
    return capacities
