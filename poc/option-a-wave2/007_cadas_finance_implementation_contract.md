# CADAS Finance vertical — implementation contract

**Scope:** financial administration only. This is not an LMS or academic-progress subsystem.

## Required service flows

### Student and billing
- Student and guardian finance references, division-scoped service package and enrollment.
- Effective-dated fee schedule with immutable versions. A billing run selects the schedule effective on the billing date.
- Recurring invoice generation uses a deterministic key such as division + enrollment + billing period + invoice type. Rerunning a billing period must not duplicate invoices.
- Issued invoice and lines are immutable. Corrections use credit/debit adjustments or void-and-reissue with an audit trail.

### Payment and receivables
- Receipt is separate from invoice. Support partial payment, overpayment/unapplied cash, later allocation and refunds/reversals.
- The updated POC now has a database guard that locks the receipt and invoice rows, serializes allocation attempts, enforces both receipt and invoice ceilings, and rejects allocation update/delete. Corrections must be represented by auditable compensating events.
- Receipt/invoice allocation is not a revenue posting. Reconciliation to the official Odoo ledger is a separate outbox workflow.

### Scholarships and discounts
- Current prototype checks percentage awards at or below 100%, but does not model program quota, per-student quota consumption, eligibility evidence, award approval state or concurrent quota reservation.
- Add scholarship_program with effective dates, budget/quota, eligibility and version; awards must reference the program and student.
- Quota reservation must lock the program row and atomically enforce remaining quota. Discounts must be applied before invoice issue and preserved on the invoice snapshot.

### Tutor payables and expenses
- Tutor contracts are effective-dated and use explicit compensation basis. Worklogs require unique source references and verified status before payable generation.
- Withholding classification/rate must come from an approved Odoo/tax mapping; never infer a statutory rate in this application.
- Operating expenses require division, cost center, supporting evidence, approval/recorded state and immutable source reference.

## Current prototype coverage and gaps

Present: student, guardian, student_guardian, service_package, enrollment, finance_invoice, invoice_line, payment_receipt, payment_allocation, scholarship_award, tutor_contract, tutor_worklog, tutor_payable and operating_expense.

Missing or incomplete:
- effective-dated fee_schedule and billing_run/idempotency record;
- credit note, debit note, refund, receipt reversal and unapplied-cash balance ledger;
- scholarship_program, quota and eligibility/evidence;
- tutor contract versioning and payable reversal;
- expense attachment metadata and approval actor history;
- invoice/payment status projection and reconciliation report;
- immutable event history for changes to issued financial records.

## Executable acceptance

The vertical remains OPEN until tests prove:
1. Billing schedule effective-date selection and deterministic recurring invoice reruns.
2. Invoice issue snapshot immutability and auditable corrections.
3. Partial, excess/unapplied and subsequent payment allocation.
4. Concurrent allocation ceiling under receipt-row and invoice-row locks.
5. Refund/reversal creates new events and never deletes receipt/allocation history.
6. Scholarship quota contention cannot overspend the program quota.
7. Tutor payable uses the contract version effective on the work date and only verified worklogs.
8. Expense evidence and cost-center scoping are enforced.
9. Aging and management reports reconcile to invoice/receipt/allocation source totals.
10. Cross-division records are rejected at DB and service/API boundaries.

## Official ledger boundary

The CADAS tables are operational subledger/source records only. Odoo remains the sole official GL/AR/AP and tax ledger. No duplicate posting, statutory tax calculation or Coretax filing is authorized by this POC.
