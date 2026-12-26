# Architecture

HEART is a Python command-line batch application. It has no network listener, database, external service, or runtime package dependency.

1. data.py reads UTF-8 CSV files, parses ISO dates and numeric demand, rejects duplicate date/resource pairs, and verifies at least two consecutive daily points per resource.
2. models.py exposes naive, moving-average, linear-trend, and seasonal-naive methods. It calculates MAE, RMSE, signed mean error, and WAPE, and evaluates models with expanding-window forecasts at a configurable lead time.
3. forecast.py groups each resource's observations, evaluates candidate methods at the requested horizon when sufficient history is available (otherwise at one day), and generates daily predictions.
4. planning.py optionally calculates estimated required capacity and the difference from supplied current capacity, with validation for numeric range and planning assumptions.
5. monitoring.py reads a saved schema-versioned forecast and compares predictions with actual observations only when resource and date both match. It reports MAE, RMSE, signed mean error, WAPE, scored coverage, unmatched actual rows, and resources still awaiting actuals.
6. cli.py exposes four operational commands: validate performs input preflight and optional strict capacity checks; forecast produces deterministic predictions and optional capacity estimates; evaluate performs chronological model backtesting; score measures the realized performance of a previously saved forecast.
7. Output payloads are documented as JSON Schemas under schemas/. Contract tests validate actual CLI responses, including ISO date fields, against those schemas.
8. deploy/ contains Windows PowerShell and POSIX shell wrappers for strict preflight followed by a timestamped forecast run. A tag-triggered workflow publishes multi-platform containers to GHCR with an SBOM and build provenance.

Each backtest origin uses only observations available before that origin. The prediction is compared with the observation at the requested lead time. This keeps the evaluation chronological and avoids using future observations during fitting.

The code keeps data loading, statistical baselines, orchestration, capacity arithmetic, and command-line behavior separate so they can be tested independently. All forecasts are deterministic for identical input and options.
