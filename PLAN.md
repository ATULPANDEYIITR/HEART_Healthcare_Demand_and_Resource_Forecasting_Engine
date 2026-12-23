# HEART delivery plan

## Purpose

HEART (Healthcare Demand and Resource Forecasting Engine) produces transparent, short-horizon forecasts for aggregated daily healthcare operational demand and optional capacity-gap estimates. It is an operational planning aid, not a clinical decision-support system.

## Definition of done

- [x] Define and document daily demand and optional capacity CSV contracts.
- [x] Reject malformed, duplicate, non-finite, negative, and non-consecutive daily observations.
- [x] Provide deterministic naive, moving-average, linear-trend, and seasonal-naive forecasts.
- [x] Select an eligible baseline through expanding-window, one-step-ahead evaluation when `auto` is requested.
- [x] Report MAE, RMSE, and WAPE with explicit historical-evaluation limitations.
- [x] Estimate capacity from peak forecast demand, target utilization, and a safety factor.
- [x] Provide an installable Python package, CLI, versioned JSON output, sample data, and environment defaults.
- [x] Add automated tests, Ruff linting, Python 3.11-3.15 CI, and monthly Dependabot checks.
- [x] Provide a non-root Docker image and read-only Compose example.
- [x] Document setup, usage, configuration, architecture, deployment, privacy, and troubleshooting.
- [x] Verify GitHub-hosted clean checkouts, package installation, lint, tests, wheel build, and CLI smoke tests. One final Python 3.13 matrix job remained queued on the latest run; the preceding full matrix run passed all five versions.
- [x] Build and run the Docker Compose example in GitHub Actions; its JSON output is validated.
- [ ] Create the requested backup and release Git tags. The connected GitHub interface does not expose tag/release creation. The original commit is preserved on the `backup-before-agent` branch instead.

## Prioritized milestones and decisions

1. **Core forecasting:** use deterministic statistical baselines and the Python standard library. This avoids runtime dependencies and keeps the calculations inspectable. Require Python 3.11 or newer.
2. **Data quality and evaluation:** require equally spaced daily observations per resource and reject gaps rather than silently interpolating. Compare candidate methods using chronological expanding-window evaluation.
3. **Operational capacity planning:** use `ceil(peak forecast * safety factor / target utilization)`. The operator must select utilization and safety factor according to local policy.
4. **Delivery and controls:** package a CLI, JSON output, tests, CI, Dependabot, and a non-root container. No patient-level processing, hosted API, paid infrastructure, or external service was added because the original repository had no such deployment target or credentials.

## Delivery boundaries

HEART remains a command-line batch tool. The Docker image and Compose configuration are deployment artefacts; no image registry, cloud runtime, production data, or live service URL is configured.
