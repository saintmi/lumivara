> **HISTORICAL DESIGN — superseded 2026-12-29:** This document describes the former Frappe/ERPNext/MariaDB and/or Odoo-era implementation. It is retained for audit history and behavior-reference only. Do not execute its runtime, schema, database, posting, integration or deployment instructions. Current authority is [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3: Vercel serverless + FastAPI + Neon PostgreSQL 18, with native Lumivara Finance/Tax still subject to implementation and acceptance.

# P6 Controlled Maintenance Trial Protocol

Status: **Protocol prepared — execution evidence pending**  
Scope: Equipment installation, commissioning, warranty, preventive maintenance, calibration, service visits, role permissions and private attachments.

## 1. Safety boundary

- Run only on a disposable or controlled non-production site using the exact merged Lumivara P6 revision.
- Use synthetic customers, equipment, serial numbers, stock and documents. Do not use live customer or patient data.
- Do not connect this trial to production accounting, production stock, tax submission or live ERPNext/Odoo posting.
- Record the site name, deployed commit SHA, Frappe version and ERPNext version before testing.
- Do not mark a scenario passed unless the operator performed the action and observed the result.

## 2. Roles to exercise

| Role | Required checks |
|---|---|
| Maintenance User | Create/update permitted service records; cannot approve handover or warranty claim; cannot download permlevel-1 signatures, calibration certificates or claim evidence by direct private URL. |
| Maintenance Manager | Review and approve handover/claims; can read restricted attachment fields and download their private files. |
| System Manager | Full administrative access; can read restricted fields and download private files. |

Use separate authenticated test accounts for each role. Do not test all roles by switching one administrator account's role list.

## 3. Trial scenarios

### P6-T01 — Installation and commissioning

1. Create an equipment registry record linked to an ERPNext Serial No.
2. Create an installation handover in Draft.
3. Complete required commissioning checklist items and attach a synthetic customer signature.
4. Verify a required failed checklist item blocks handover.
5. Verify Maintenance User cannot approve the handover.
6. Verify Maintenance Manager can approve only when all required checks pass.
7. Verify the equipment registry changes to Installed and records commissioning/handover metadata.
8. Attempt direct access to the private handover signature as each role.

Expected: invalid handovers are blocked; only an authorized manager can approve; signature is private and respects field-level permissions.

### P6-T02 — Warranty claim

1. Create a warranty registration linked to a submitted Delivery Note and an equipment registry record.
2. Create a claim within the warranty period.
3. Attach synthetic claim evidence.
4. Exercise Draft → Submitted → Under Review.
5. Verify only Maintenance Manager or System Manager can approve/reject.
6. Complete an approved claim only with a service visit for the same equipment and resolution notes.
7. Attempt direct access to claim evidence as each role.

Expected: invalid dates and invalid state transitions are blocked; reviewer identity/timestamp are server-set; private evidence respects field-level permissions.

### P6-T03 — Preventive maintenance

1. Create an active PM schedule for the equipment.
2. Create a Preventive Maintenance service visit linked to that schedule.
3. Complete the visit with a next due date.
4. Verify the PM schedule and equipment registry next-PM date are updated.
5. Run the due-alert generator and verify an idempotent alert for the due date.
6. Repeat the generator and verify it does not create a duplicate.

Expected: PM completion updates the schedule and registry consistently; alerts are idempotent.

### P6-T04 — Calibration

1. Create a calibration service visit.
2. Attempt to complete it without a certificate and verify it is rejected.
3. Attach a synthetic calibration certificate and complete the visit.
4. Attempt direct private-file access as each role.

Expected: completed calibration requires a certificate; the certificate is private and respects field-level permissions.

### P6-T05 — Service visit and spare parts

1. Create a submitted Material Issue for a synthetic spare part.
2. Create a service visit consuming part of the issued quantity.
3. Verify part cost is sourced from the submitted Material Issue.
4. Attempt to allocate more than the remaining issued quantity and verify rejection.
5. Verify Equipment 360 displays the service visit and part-cost totals.
6. Do not perform this scenario against production stock.

Expected: allocations never exceed the submitted Material Issue detail quantity; costs and Equipment 360 totals reconcile.

## 4. Evidence register

Complete one row per scenario. Attach only synthetic-data evidence.

| Scenario | Environment + commit SHA | Tester role/account alias | Record IDs | Expected result | Actual result | Evidence reference | Pass/Fail |
|---|---|---|---|---|---|---|---|
| P6-T01 Installation/commissioning | | | | | | | |
| P6-T02 Warranty claim | | | | | | | |
| P6-T03 Preventive maintenance | | | | | | | |
| P6-T04 Calibration | | | | | | | |
| P6-T05 Service visit/parts | | | | | | | |

## 5. Exit and sign-off

P6 operational trial is complete only when:

- All five scenarios have recorded actual results and evidence references.
- Each of the three roles has been tested with separate accounts.
- Direct private-file access has been checked for handover signature, calibration certificate and warranty-claim evidence.
- No unresolved critical/high-severity defect remains.
- The responsible business owner signs off the trial evidence.

This protocol is not evidence that the trial has been executed. The operational gate remains open until the evidence register is completed and signed off.
