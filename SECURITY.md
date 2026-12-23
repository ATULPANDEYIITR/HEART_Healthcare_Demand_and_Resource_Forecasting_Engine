# Security policy

## Supported use

HEART is designed for local or controlled-environment processing of aggregated, non-identifying operational data. It has no runtime network calls and no runtime third-party dependencies. Do not place patient identifiers, credentials, or secrets in input files, issue reports, logs, or repository commits.

## Reporting a vulnerability

Please use GitHub's **Report a vulnerability** feature for this repository to send a private security advisory. Include the affected version, impact, and a minimal reproduction where safe. Do not publish exploit details before a fix is available.

## Maintainer practices

- Keep runtime dependencies at zero unless a reviewed requirement justifies a change.
- Review Dependabot updates and GitHub Actions version changes before merging.
- Do not commit real operational data, access tokens, .env files, or personal information.
- Run the test and lint suites before releasing changes.
