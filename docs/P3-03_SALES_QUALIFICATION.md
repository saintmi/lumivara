# P3-03 — Sales qualification evidence

## Scope
- Store customer qualification evidence with document type, reference, attachment, issue/expiry dates and review outcome.
- Record who reviewed verified evidence and when.
- Require an explanation for rejected evidence and prevent impossible issue/expiry date order.

## Source document intake
- Store uploaded PO, SO, Surat Pesanan and quotation-request source documents with extracted JSON payload and review state.
- Validate extracted payload as JSON and require review notes for rejection.
- Verification records reviewer and timestamp. Any source/customer/type/payload change resets verification to Pending Review. Only a verified document with reviewer evidence may be submitted, and only Sales Manager/System Manager may submit. Submission does not create Sales Orders, Delivery Notes, Sales Invoices or accounting entries.
- OCR/extraction engine integration is not activated by this record; extracted content must be reviewed before downstream use.

## Policy boundary
This is an evidence register only. It does not decide customer legal qualification, block quotations/orders, set credit limits, infer tax treatment, or approve pricing/discounts. Such rules require explicit owner-approved policy and separate tests. Source-document OCR must remain review-first; no extracted value is auto-submitted.

## Acceptance
Clean-site install/migrate, controller tests, role/permission tests, audit/change history and attachment access tests must pass before rollout.
