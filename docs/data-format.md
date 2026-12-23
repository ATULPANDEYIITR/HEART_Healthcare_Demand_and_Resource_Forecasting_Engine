# Data format

## Demand observations

UTF-8 CSV fields: date,resource,demand.

- date: calendar date in strict YYYY-MM-DD form.
- resource: stable, non-empty resource name (maximum 120 characters).
- demand: finite numeric value greater than or equal to zero.

Every resource needs at least two consecutive calendar days. Each date/resource pair must be unique. Multiple resources may share the same date. Additional input columns are ignored. The application sorts rows by resource and date before forecasting.

## Capacity observations

Optional UTF-8 CSV fields: resource,capacity. Capacity is a non-negative whole number. A resource without a capacity row is forecast but omitted from the capacity comparison.

## Privacy

Use aggregate operational counts only. Patient identifiers and patient-level clinical records are outside the data contract and must not be supplied. The tool does not connect to an electronic health record.
