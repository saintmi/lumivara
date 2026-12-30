from api.accounting import JournalLineInput, router
from api.index import app

routes = {(method, route.path) for route in router.routes for method in (route.methods or set())}
required = {
    ("POST", "/v1/{division}/accounting/journals"),
    ("POST", "/v1/{division}/accounting/journals/{journal_id}/post"),
    ("POST", "/v1/{division}/accounting/journals/{journal_id}/reverse"),
    ("POST", "/v1/{division}/accounting/opening-balances"),
    ("POST", "/v1/{division}/accounting/periods/{period_id}/close"),
    ("POST", "/v1/{division}/accounting/periods/{period_id}/reopen"),
    ("GET", "/v1/{division}/accounting/reconciliation"),
}
missing = required - routes
assert not missing, f"Missing accounting routes: {sorted(missing)}"
for route in router.routes:
    if route.path in {path for _, path in required if _ == "POST"}:
        parameters = route.dependant.header_params
        assert any(p.alias == "Idempotency-Key" for p in parameters), (
            f"Accounting mutation lacks Idempotency-Key: {route.path}"
        )
try:
    JournalLineInput(account_id="00000000-0000-0000-0000-000000000001", debit="10", credit="10")
except Exception:
    pass
else:
    raise AssertionError("A journal line with both debit and credit must be rejected")
try:
    JournalLineInput(account_id="00000000-0000-0000-0000-000000000001", debit="0", credit="0")
except Exception:
    pass
else:
    raise AssertionError("A zero-value journal line must be rejected")
JournalLineInput(account_id="00000000-0000-0000-0000-000000000001", debit="10", credit="0")
JournalLineInput(account_id="00000000-0000-0000-0000-000000000002", debit="0", credit="10")
print("accounting API contract and line validation: PASS")
