# JSON output contracts

HEART emits JSON for all three CLI commands. The schemas are versioned independently of the Python package and describe the public payload shape. A schema match verifies structure and basic field constraints; it does not establish source-data accuracy or forecasting quality.

| Command | Schema | Purpose |
|---|---|---|
| `validate` | [validation-output.schema.json](../schemas/validation-output.schema.json) | Input counts, date coverage, capacity mapping, and warnings |
| `forecast` | [forecast-output.schema.json](../schemas/forecast-output.schema.json) | Per-resource predictions, backtest diagnostics, and optional capacity plan |
| `evaluate` | [evaluation-output.schema.json](../schemas/evaluation-output.schema.json) | Chronological backtest metrics at the requested lead time |

## Validate inputs before forecasting

```bash
heart-forecast validate \
  --input data/sample_daily_demand.csv \
  --capacity-file data/sample_capacity.csv \
  --output validation.json
```

The report's `valid` field means that the demand CSV and, when supplied, capacity CSV passed the parser's structural and numeric rules. Capacity coverage mismatches remain warnings because they do not make either CSV malformed:

- `resources_without_capacity`: demand resources that have no capacity row.
- `capacity_resources_without_demand`: capacity rows that have no matching demand series.
- `matched_resource_count`: resources that can be compared in the capacity plan.

A missing capacity file is represented by `capacity: null`. No warnings are generated for capacity coverage when the user did not provide a capacity file.

## Validate a payload in Python

Install the development extra, which includes jsonschema:

```bash
python -m pip install -e ".[dev]"
python - <<'PY'
import json
from jsonschema import Draft202012Validator, FormatChecker

with open("schemas/forecast-output.schema.json", encoding="utf-8") as file:
    schema = json.load(file)
with open("forecast.json", encoding="utf-8") as file:
    payload = json.load(file)

Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)
print("Forecast payload matches the HEART output contract.")
PY
```

The same pattern applies to the validation and evaluation schema files. Date fields use the JSON Schema `date` format. The automated tests run schema checks against actual CLI output for each command.
