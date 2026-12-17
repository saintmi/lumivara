# CI Status

The CI workflow is defined in [ci.yml](../.github/workflows/ci.yml).

- Static/package job validates metadata, Python syntax, Ruff lint and formatting.
- Clean-site job initializes pinned Frappe v16.66.0 and ERPNext v16.63.0, installs the Lumivara app on a disposable site, migrates and runs app tests.
- CI must pass before this bootstrap is considered complete.
- A passing bootstrap pipeline is not evidence of completed business workflows or production readiness.
