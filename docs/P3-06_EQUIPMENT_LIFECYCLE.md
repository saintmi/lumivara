# P3-06 — Equipment lifecycle

## Scope
- Register customer-installed equipment against an existing ERPNext Serial No.
- Capture customer, installation site, commissioning date, warranty end, preventive-maintenance due date and calibration due date.
- Record service visits, service type, technician, result, next due date, notes and certificate attachment.
- Require a certificate for completed calibration and prevent service visits on retired equipment.

## Boundaries
The registry does not create Serial No masters, issue/consume stock, create invoices, recognize warranty provisions or post accounting. Parts consumption and service billing require separate approved workflows.

## Acceptance
Clean-site install/migrate, unique serial assignment, customer/site permission tests, service-history audit, certificate access controls and administrator UAT are required before rollout.
