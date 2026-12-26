# HEART delivery plan

## Purpose

HEART (Healthcare Demand and Resource Forecasting Engine) produces transparent short-horizon forecasts for aggregated daily healthcare operational demand and optional capacity-gap estimates. It is an operational planning aid, not a clinical decision-support system.

## Definition of done

- [x] Define and document daily demand and optional capacity CSV contracts.
- [x] Reject malformed, duplicate, non-finite, negative, and non-consecutive daily observations.
- [x] Provide deterministic naive, moving-average, linear-trend, and seasonal-naive forecasts.
- [x] Select an eligible baseline using expanding-window historical evaluation aligned to the requested forecast horizon when sufficient history exists, with one-day fallback for short series.
- [x] Report MAE, RMSE, signed mean error, and WAPE with explicit historical-evaluation limitations.
- [x] Expose a configurable forecast horizon for standalone evaluation.
- [x] Estimate capacity from peak forecast demand, target utilization, and a safety factor, with numeric-range and input validation.
- [x] Provide an installable Python package, CLI, versioned JSON output, sample data, and environment defaults.
- [x] Add automated tests, Ruff linting, Python 3.11-3.15 CI, wheel builds, CLI smoke tests, and monthly Dependabot checks.
- [x] Provide a non-root, network-isolated Docker image and read-only Compose example.
- [x] Verify the Docker Compose batch run and validate its JSON output in hosted CI.
- [x] Add a preflight CSV validation command with resource-level date coverage and explicit capacity mapping warnings.
- [x] Publish versioned JSON output schemas and validate CLI payloads against them in automated tests.
- [x] Score previously saved forecasts against realized aggregate demand with explicit resource/date matching and unscored coverage.
- [x] Accept sparse/single-day actual observations for scoring without weakening forecasting training-data continuity checks.
- [x] Add optional MAE, WAPE, and absolute-bias score quality gates with threshold breach reporting.
- [x] Add strict capacity preflight mode and scheduled-run wrappers for Windows and Linux.
- [x] Add a version-tagged multi-platform GHCR publishing workflow with SBOM and provenance generation.
- [x] Document setup, usage, configuration, architecture, deployment, privacy, modeling limitations, and troubleshooting.
- [ ] Create backup and release Git tags. The connected GitHub interface does not expose tag or release creation; the original commit is preserved on the `backup-before-agent` branch.

## Prioritized milestones and decisions

1. **Core forecasting:** deterministic statistical baselines and Python standard library only.
2. **Data quality and evaluation:** consecutive daily observations, reject gaps, chronological expanding-window evaluation at a meaningful forecast lead time.
3. **Operational capacity planning:** `ceil(peak forecast * safety factor / target utilization)`, with validation for unsafe assumptions and numeric overflow.
4. **Delivery and controls:** installable CLI, JSON output, tests, CI, Dependabot, and a non-root network-isolated container.

## Delivery boundaries

HEART remains a command-line batch application. It can be installed as a local CLI, run as a scheduled job, or packaged into a hardened Docker image. The GHCR publishing workflow is configured but requires a version tag to publish. No hosted web application, database, production dataset, or live service URL is provisioned. Production use still requires local operational validation, access-controlled storage, and an accountable operator.
