# P3-03 — Sales qualification evidence

## Scope
- Store customer qualification evidence with document type, reference, attachment, issue/expiry dates and review outcome.
- Record who reviewed verified evidence and when.
- Require an explanation for rejected evidence and prevent impossible issue/expiry date order.

## Policy boundary
This is an evidence register only. It does not decide customer legal qualification, block quotations/orders, set credit limits, infer tax treatment, or approve pricing/discounts. Such rules require explicit owner-approved policy and separate tests. Source-document OCR must remain review-first; no extracted value is auto-submitted.

## Acceptance
Clean-site install/migrate, controller tests, role/permission tests, audit/change history and attachment access tests must pass before rollout.
