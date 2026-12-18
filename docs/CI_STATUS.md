# CI Status

The CI workflow is defined in [ci.yml](../.github/workflows/ci.yml).

- Static/package job validates metadata, Python syntax, Ruff lint and formatting.
- Clean-site job initializes pinned Frappe v16.66.0 and ERPNext v16.63.0, installs the Lumivara app on a disposable site, migrates and runs app tests.
- Migration is idempotent by construction: patches verify constraint existence before ALTER and the company-scope migration guard is read-only; adding a second migrate gate in CI is planned follow-up hardening.
- CI must pass at the exact pull-request head SHA before the finalization integration branch may merge.
- A passing bootstrap pipeline is not evidence of completed business workflows or production readiness.
