# Changelog

## Unreleased

- Allow post-forecast scoring with sparse or single-day actual observations while retaining strict continuity rules for forecasting input.
- Add optional MAE, WAPE, and absolute-bias quality gates with machine-readable breach details and distinct non-zero CLI exit codes.
- Add regression coverage for sparse actuals, duplicate rows, threshold breaches, passing thresholds, and undefined WAPE.
- Added a preflight `validate` command that summarizes demand coverage and reports unmatched or missing capacity rows.

## 0.2.0 - 2026-12-26

- Added the `score` command for post-forecast monitoring against realized resource/day observations, with per-resource and aggregate error metrics and explicit unscored coverage.
- Added strict capacity preflight mode for scheduled runs.
- Added cross-platform scheduled-run wrappers and tag-triggered multi-platform GHCR publishing with SBOM and provenance.
- Published a JSON Schema for scoring output and expanded automated CLI contract tests.
- Published JSON Schemas for validation, forecast, and evaluation output; contract tests validate CLI payloads and date formats.
- Aligned automatic baseline selection with the requested forecast horizon when sufficient daily history is available; retained a one-day fallback for shorter series.
- Added a configurable lead time to the standalone backtesting command.
- Added signed forecast-bias reporting and numeric-stability safeguards for very large finite values.
- Tightened capacity assumptions, malformed forecast entry validation, CSV boundary handling, and CLI failure messages.
- Isolated the batch container from the network and added Docker base-image update checks.

## 0.1.0 - 2026-12-23

- Added a Python package for aggregated daily healthcare operational demand forecasting.
- Added naive, moving-average, linear-trend, and seasonal-naive baselines with expanding-window evaluation.
- Added optional capacity-gap estimates based on peak forecast demand, target utilization, and safety factor.
- Added CSV validation, JSON CLI output, synthetic sample data, automated tests, CI, Dependabot, and Docker support.
- Documented intended use, assumptions, privacy boundaries, and operational limitations.
