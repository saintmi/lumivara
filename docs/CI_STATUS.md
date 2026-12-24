# CI Status

The CI workflow is defined in [ci.yml](../.github/workflows/ci.yml).

- Static/package job validates metadata, Python syntax, Ruff lint and formatting.
- Clean-site job initializes pinned Frappe v16.66.0 and ERPNext v16.63.0, installs the Lumivara app on a disposable site, migrates and runs app tests.
- Migration is idempotent by construction: patches verify constraint existence before ALTER and the company-scope migration guard is read-only; adding a second migrate gate in CI is planned follow-up hardening.
- For any code change, both `package-and-static` and `clean-site-install` must pass on the exact head SHA. New work follows the owner-authorized `main` or `production` branch policy; do not create or use feature, integration, disposable, marathon, docs or test branches. Do not merge or promote without owner authorization. After any authorized integration, verify both jobs again on the resulting mainline SHA.
- A passing bootstrap pipeline is not evidence of completed business workflows or production readiness.
