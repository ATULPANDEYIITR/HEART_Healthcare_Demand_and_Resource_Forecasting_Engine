# HEART delivery plan

## Purpose

HEART (Healthcare Demand and Resource Forecasting Engine) produces transparent, short-horizon forecasts for aggregated daily healthcare operational demand and optional capacity-gap estimates. It is a planning aid, not a clinical decision-support system.

## Definition of done

- [x] Define a documented daily CSV contract and reject malformed, duplicate, non-finite, negative, or non-consecutive observations.
- [x] Provide reproducible naive, moving-average, linear-trend, and seasonal-naive forecasting baselines.
- [x] Select a baseline using expanding-window, one-step-ahead historical evaluation when `auto` is requested.
- [x] Report MAE, RMSE, and WAPE without presenting historical fit as a performance guarantee.
- [x] Estimate required capacity from peak forecast, target utilization, and an explicit safety factor.
- [x] Provide a CLI, machine-readable JSON output, examples, and environment-based defaults.
- [x] Add automated tests, linting configuration, Python 3.11-3.15 CI, and dependency update configuration.
- [x] Provide a non-root container image and a read-only Compose example.
- [x] Document setup, data handling, model assumptions, limits, and security boundaries.
- [ ] Verify a fresh Git clone, remote CI success, and Docker image build. GitHub DNS and Docker are unavailable in this execution environment; remote CI can be checked after the first push.
- [ ] Create and push `backup-before-agent` and release tags. The connected GitHub operations support branch creation and branch-ref updates but do not expose Git tag creation.

## Prioritized milestones and decisions

1. **Core forecasting:** implement deterministic baselines with the Python standard library. This avoids adding a runtime dependency and keeps the calculations inspectable. Support maintained Python versions starting at 3.11.
2. **Data quality and evaluation:** require consecutive daily observations per resource; reject gaps rather than silently interpolating. Compare methods with an expanding-window holdout and publish evaluation metrics.
3. **Operational capacity planning:** size capacity against the maximum forecast demand using `ceil(peak / utilization * safety_factor)`. Users must choose utilization and safety factor for their setting.
4. **Delivery and controls:** package a CLI, JSON output, tests, CI, Dependabot, and a non-root Docker image. No web service, patient-level data processing, hosted infrastructure, or paid service is introduced because the repository had no existing deployment target or credentials.
