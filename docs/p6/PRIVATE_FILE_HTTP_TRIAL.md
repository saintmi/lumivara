# P6 private attachment HTTP trial

This harness sends real HTTPS GET requests to an explicitly supplied non-production Lumivara endpoint. It does not create users, discover files, issue credentials, or assume a deployment URL.

## Required matrix

Supply one case for every combination of the three restricted fields and four roles:

- Fields: `certificate_file`, `handover_signature`, `evidence_file`.
- Roles: Guest (no cookie), Maintenance User, Maintenance Manager, System Manager.
- Expected status: Guest and Maintenance User must receive 403 or 404; Maintenance Manager and System Manager must receive 200 for each valid private file.
- Add separate public-file regression cases in the release trial; do not use a public URL as a substitute for private-field coverage.

## Run

1. Create disposable test users and synthetic private attachments on a disposable site.
2. Obtain the exact `file_url` for each field and each attachment; verify each URL uses HTTPS.
3. Export authenticated Frappe session cookies to temporary secret environment variables. Never put cookie values in the JSON or shell history.
4. Set `LUMIVARA_P6_HTTP_CASES` to a JSON array. Each object has `role`, `field`, `url`, `expected_status`, and (for authenticated roles) `cookie_env`.
5. Run:

```bash
python scripts/p6_private_file_http_matrix.py
```

Example shape (replace all URLs and environment variable names with disposable test values):

```json
[
  {"role":"Guest","field":"certificate_file","url":"https://staging.example.test/private/files/certificate.pdf","expected_status":[403,404]},
  {"role":"Maintenance User","field":"certificate_file","url":"https://staging.example.test/private/files/certificate.pdf","cookie_env":"P6_COOKIE_MAINTENANCE_USER","expected_status":[403,404]},
  {"role":"Maintenance Manager","field":"certificate_file","url":"https://staging.example.test/private/files/certificate.pdf","cookie_env":"P6_COOKIE_MAINTENANCE_MANAGER","expected_status":[200]},
  {"role":"System Manager","field":"certificate_file","url":"https://staging.example.test/private/files/certificate.pdf","cookie_env":"P6_COOKIE_SYSTEM_MANAGER","expected_status":[200]}
]
```

The full input must contain all twelve role/field combinations. The script does not print cookies. It rejects missing coverage and fails if a response differs from the expected status.

## Evidence to archive

Record the target build SHA, proxy/web-server version, test user role, field, file URL (redact tokens/query secrets), HTTP status, response headers including cache controls, timestamp, test operator and result. Repeat through the supported reverse proxy. The harness result is not owner sign-off; the five-scenario maintenance trial and owner approval remain separate P6 gates.
