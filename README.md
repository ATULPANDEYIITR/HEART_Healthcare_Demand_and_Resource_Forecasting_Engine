# HEART: Healthcare Demand and Resource Forecasting Engine

HEART is a small, transparent forecasting toolkit for **aggregated daily healthcare operational demand**. It forecasts resource series such as emergency visits, occupied beds, or admissions and can compare peak forecast demand with current capacity. It is designed for reproducible planning experiments and operational analysis, not patient-level prediction or clinical decision-making.

## Features

- Four inspectable forecasting baselines: naive, moving average, linear trend, and seasonal naive.
- Automatic model selection using expanding-window evaluation aligned to the requested forecast horizon when enough history exists.
- Forecast evaluation reports signed mean-error bias alongside MAE, RMSE, and WAPE.
- Optional capacity planning with a target utilization and explicit safety factor.
- Strict daily CSV validation, a preflight coverage report, and stable JSON output for downstream tools.
- Machine-readable JSON Schemas for validation, forecast, and backtest results, checked in CI.
- Python CLI, automated tests and CI, and a non-root Docker image.
- No third-party runtime dependencies.

## Requirements

- Python 3.11 or newer.
- Optional: Docker Engine with the Compose plugin.

## Installation

~~~bash
python -m venv .venv
# Linux/macOS
. .venv/bin/activate
# Windows PowerShell
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
~~~

The runtime package uses only the Python standard library. The dev extra installs pytest, Ruff, and jsonschema for local quality checks and output-contract tests.

## Input data

Demand input is a UTF-8 CSV with these required columns:

| Column | Meaning | Validation |
|---|---|---|
| date | Observation day | ISO date YYYY-MM-DD |
| resource | Resource or demand-series name | Non-empty, at most 120 characters |
| demand | Observed daily demand | Finite, non-negative number |

Each resource must contain at least two consecutive daily observations. A date/resource pair may appear only once. Gaps are rejected; HEART does not silently interpolate or impute missing days. Additional columns are ignored. Use aggregated counts or occupancy totals only. Do not include names, medical record numbers, dates of birth, free-text clinical notes, or other patient-identifying information.

Optional capacity input is a UTF-8 CSV with resource,capacity columns. Capacity values must be non-negative integers and resource names must match the demand CSV.

Example files are in data/. They are synthetic and are not real facility observations.

## Usage

Validate both input files before running a forecast:

~~~bash
heart-forecast validate --input data/sample_daily_demand.csv --capacity-file data/sample_capacity.csv --output validation.json
~~~

The validation report summarizes observation counts and date coverage per resource. It also identifies demand resources without capacity rows and capacity rows that do not match any demand series. These mismatches are warnings, not file-format failures; review them before interpreting a capacity plan.

Forecast all resources for 14 days using automatic baseline selection:

~~~bash
heart-forecast forecast --input data/sample_daily_demand.csv --horizon 14 --method auto --output forecast.json
~~~

Evaluate candidate methods at a three-day lead time over five historical forecast origins:

~~~bash
heart-forecast evaluate --input data/sample_daily_demand.csv --test-size 5 --forecast-horizon 3
~~~

Include an optional capacity comparison:

~~~bash
heart-forecast forecast --input data/sample_daily_demand.csv --capacity-file data/sample_capacity.csv --horizon 14 --target-utilization 0.85 --safety-factor 1.10 --output forecast.json
~~~

On Windows PowerShell, the last example can be entered on one line or continued with a backtick. Omit --output to print JSON to the terminal; pass --output - for explicit stdout. The output file is replaced atomically after successful serialization.

Available methods are auto, naive, moving_average, linear_trend, and seasonal_naive. The seasonal-naive method requires at least --season-length historical days. The moving-average method uses the most recent --window observations. The forecast horizon is limited to 1 through 365 days.

### Configuration

Copy .env.example to .env only as a reference, then set the environment variables in your shell. HEART does not load .env files automatically.

| Variable | Default | Purpose |
|---|---:|---|
| HEART_FORECAST_DEFAULT_HORIZON | 14 | Default forecast horizon in days (1-365) |
| HEART_FORECAST_DEFAULT_METHOD | auto | Default method or auto |

Explicit command-line options override environment defaults.

## Forecasting and capacity logic

- **Naive:** repeats the latest observed value.
- **Moving average:** repeats the mean of the latest window observations.
- **Linear trend:** fits a least-squares line to the observed series; negative projected demand is clipped to zero.
- **Seasonal naive:** repeats the most recent complete seasonal pattern, for example the last seven days for a weekly pattern.
- **Auto:** when at least five more observations than the requested horizon are available, evaluates eligible methods at that same lead time using up to seven expanding-window historical origins and chooses the lowest-MAE method. With shorter history, it falls back to one-step evaluation. It is a simple baseline selector, not a trained machine-learning model.

The `evaluate` command uses one-day-ahead evaluation by default. Set `--forecast-horizon` to compare models at another lead time. `--test-size` counts historical forecast origins, not the forecast days.

Reported MAE, RMSE, and mean error are in the units of the input series. Positive mean error indicates overforecasting; negative mean error indicates underforecasting. WAPE is a percentage and is null when the held-out actuals sum to zero. Error metrics use scaled calculations to avoid avoidable overflow for large finite demand values. Capacity required is calculated as ceil(peak forecast demand * safety factor / target utilization). The result is a mathematical scenario estimate. Set utilization and safety factor according to local operating policy and validate assumptions with the responsible operations team.

## Output

The forecast command emits JSON with schema version, horizon, selected method per resource, evaluation lead time and diagnostics, daily predictions, and (when capacity input is supplied) a capacity plan. The output deliberately does not label model results as confidence intervals or clinical risk estimates.

## Architecture

~~~text
CSV observations -> validation and grouping -> baseline evaluation -> forecast
                                                |                   |
                                                +--> model choice   +--> optional capacity plan
                                                                    |
                                                                    v
                                                              JSON output
~~~

Core modules live under src/heart_forecast/: data.py validates CSV inputs, models.py contains forecasting and metrics, forecast.py coordinates resource series, planning.py calculates capacity gaps, and cli.py exposes the commands.

Further detail: architecture.md, data-format.md, json-output.md, and limitations.md in docs/. The JSON contracts are published under schemas/.

## Testing and development

~~~bash
ruff check .
pytest -q
python -m compileall -q src tests
~~~

GitHub Actions runs linting, tests, CLI smoke checks, wheel builds, and compilation on Python 3.11 through 3.15 for pushes to main, pull requests, and manual runs. It also builds and runs the network-isolated Docker Compose example. Dependabot checks Python, Docker images, and GitHub Actions dependencies monthly.

## Docker

Build and run the example with Docker Compose:

~~~bash
docker compose --profile tools run --rm forecast
~~~

The container runs as a non-root user with no network access, drops Linux capabilities, enables no-new-privileges, uses a read-only root filesystem, mounts sample input read-only, and writes JSON to stdout. To forecast another dataset, place the CSV in data/ and adjust the Compose command or invoke the image with the desired heart-forecast arguments.

## Deployment

HEART is a command-line batch tool. The Docker image is the deployment unit for a scheduled job, workflow, or controlled analytics environment. No hosted API, cloud resources, database, credentials, or live service are provisioned by this repository. Schedule runs in an approved environment and store outputs in an access-controlled location appropriate to the data classification.

## Security and responsible use

- Supply only aggregated, non-identifying operational data.
- Treat demand forecasts as estimates, not guaranteed outcomes.
- Validate data quality, local seasonality, operational changes, and model performance before planning against the output.
- Do not use HEART to triage patients, diagnose conditions, allocate treatment, or make individual-care decisions.
- Review SECURITY.md before reporting a vulnerability.

## Troubleshooting

- **CSV header error:** confirm the required column names are present exactly: date, resource, and demand (or resource, capacity for capacity input).
- **Consecutive-date error:** check for missing days or duplicate dates for each resource. HEART intentionally does not impute missing records.
- **Season length error:** supply at least the configured number of observations per resource or choose another method.
- **No capacity plan:** confirm a capacity file was supplied and that its resource names match the demand data.
- **Command not found:** activate the virtual environment and reinstall with python -m pip install -e .
- **Invalid environment defaults:** check HEART_FORECAST_DEFAULT_HORIZON and HEART_FORECAST_DEFAULT_METHOD against the documented values.

## Project status

See PLAN.md, PROGRESS.md, and CHANGELOG.md for milestones and release history.
