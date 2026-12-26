# JSON output contracts

HEART emits JSON for all four CLI commands. The schemas are versioned independently of the Python package and describe the public payload shape. A schema match verifies structure and basic field constraints; it does not establish source-data accuracy or forecasting quality.

| Command | Schema | Purpose |
|---|---|---|
| `validate` | [validation-output.schema.json](../schemas/validation-output.schema.json) | Input counts, date coverage, capacity mapping, and warnings |
| `forecast` | [forecast-output.schema.json](../schemas/forecast-output.schema.json) | Per-resource predictions, backtest diagnostics, and optional capacity plan |
| `evaluate` | [evaluation-output.schema.json](../schemas/evaluation-output.schema.json) | Chronological backtest metrics at the requested lead time |
| `score` | [score-output.schema.json](../schemas/score-output.schema.json) | Realized forecast accuracy and date/resource coverage |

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

The same pattern applies to the validation, evaluation, and score schema files. Date fields use the JSON Schema `date` format. The automated tests run schema checks against actual CLI output for each command.


## Score realized forecast performance

```bash
heart-forecast score \
  --forecast forecast.json \
  --actual-input data/actual_daily_demand.csv \
  --output forecast-score.json
```

Only exact resource and date matches are scored. Actuals can be a single day or can contain gaps. Forecast points without actual observations remain unscored. Actual records outside the forecast's resource/date set are reported as unmatched actual coverage; they are not silently added to the metric denominator. A resource with no matching actuals is reported as `awaiting_actuals` when at least one other resource has a scored match. The command exits with an error when the entire supplied actual dataset has no matches.

The score includes MAE, RMSE, signed mean error, and WAPE for each scored resource and an aggregate across all matched points. It measures a realized period; it is not a guarantee of future accuracy.


## Optional quality gates

The score command accepts `--max-mae`, `--max-wape-percent`, and `--max-abs-bias`. Each threshold is checked against every resource with scored actuals and against the overall metric. Absolute bias is used for the bias threshold.

- `not_configured`: no thresholds were supplied.
- `passed`: all evaluated metrics are at or below their configured thresholds.
- `failed`: at least one metric exceeds a configured threshold (CLI exit code 4).
- `not_evaluable`: a configured metric is undefined, for example WAPE when matched actual demand sums to zero (CLI exit code 5).

The scoring JSON is written before either non-zero quality-gate exit code is returned, so scheduled systems can archive and inspect the diagnostic result.
