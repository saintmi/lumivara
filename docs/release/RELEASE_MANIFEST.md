# Lumivara release manifest — candidate baseline

Status: **CI baseline only; not production approval**  
Last verified against repository main: 2026-12-20  
Control repository: https://github.com/saintmi/lumivara

## Version pins observed in CI

| Component | Candidate pin | Evidence / limitation |
|---|---|---|
| Frappe Framework | `v16.66.0` | `.github/workflows/ci.yml` |
| ERPNext | `v16.63.0` | `.github/workflows/ci.yml` |
| Python | `3.14` | CI setup-python |
| Node.js | `24` | CI setup-node |
| MariaDB | `11.8` | CI service image |
| Redis | `7` | CI service image |
| Yarn | `1.22.22` | CI global install |
| Lumivara | exact Git commit SHA required | Populate from the release candidate commit; never use a moving branch as release identity |

These are reproducible CI inputs, not a validated production hosting matrix. Record exact image digests, OS image, package lock/requirements hashes, bench version and app dependency SHAs in the signed release record before deployment.

## Required release identity

A release candidate is valid only when all fields are recorded:

- Lumivara Git commit SHA and clean working-tree proof.
- Frappe and ERPNext exact commit SHAs corresponding to the tags above.
- Python, Node, MariaDB, Redis and OS image digest.
- Bench version and Python dependency lock/hash.
- Installed app list and each app commit SHA.
- Database schema/migration version.
- Build artifact checksum and SBOM reference.
- Configuration revision identifier (never secret values).
- Backup identifier and restore rehearsal evidence.
- CI workflow run URL with both jobs green.

## Environment and secret controls

- Store credentials in the hosting secret manager; never in repository files, DocTypes, fixtures, logs or roadmap.
- Keep Odoo URL/database/user/API secret absent or disabled until P4 owner approval and disposable integration proof.
- Keep official tax fixture metadata in controlled configuration and actual templates in private files; do not commit taxpayer data or official customer documents.
- Keep production stock, accounting and tax submission integrations disabled until their phase gates are signed.
- Use separate credentials and databases for development, CI, staging and production.
