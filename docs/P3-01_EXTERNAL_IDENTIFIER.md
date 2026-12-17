# P3-01 — External Identifier Mapping

## Scope

The first shared-master-data slice records an external identifier against an existing ERPNext master record. It does not create, merge, or overwrite Customer, Supplier, Item, UOM, Warehouse, or Company records.

## Contract

- One external identifier is unique within its source system.
- The same identifier text may exist in a different source system.
- Source-system and external-ID values are trimmed but otherwise preserved. Case folding and punctuation normalization are intentionally not assumed.
- The internal target must be an existing record of an allowlisted master DocType.
- The initial allowlist is Company, Customer, Item, Supplier, UOM, and Warehouse.
- Only System Manager can access the DocType until the role/company/branch/warehouse permission matrix is defined and tested.
- Changes are tracked by Frappe's document change timeline.
- Uniqueness is enforced both in server-side validation and by a composite database unique constraint.

## Explicit non-goals

- No fuzzy matching or automatic duplicate merge.
- No automatic master creation from Odoo or other source systems.
- No inferred legal identity, customer qualification, credit, tax, or branch policy.
- No accounting entries or ERPNext AR/AP/GL ownership.

## Acceptance

The slice is accepted only after clean-site install/migrate, app tests, and static checks pass in CI. It remains subject to administrator UAT before operational rollout.
