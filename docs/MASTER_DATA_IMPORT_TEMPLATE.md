# Lumivara clean-start master-data import template

These templates are CSV headers for the standalone import API. Save each dataset as UTF-8 CSV, one file per entity. Do not include transaction history, opening balances, opening stock, invoices, payments, enrollments or attendance.

## Supplier Alkes

| Entity | CSV header |
|---|---|
| Suppliers | `supplier_code,legal_name,tax_identifier,contact_name,email,phone,address_json` |
| Customers | `customer_code,legal_name,customer_type,tax_identifier,email,phone,contact_name,billing_address_json,shipping_address_json,external_reference` |
| Units of measure | `code,name,precision` |
| Product categories | `code,name,parent_code` |
| Products | `sku,name,description,category_code,base_uom_code,manufacturer,brand,barcode,requires_batch,requires_serial` |
| Warehouses | `code,name,location_text,is_quarantine` |

Import units of measure and product categories before products. A product's `base_uom_code` and optional `category_code` must already exist. `requires_batch` and `requires_serial` accept true/false and cannot both be true. Use JSON objects in address columns, for example `{"street":"Jalan Contoh 1","city":"Balikpapan"}`.

## CADAS

| Entity | CSV header |
|---|---|
| Students | `student_code,full_name,guardian_name,guardian_phone,email,school_name,grade_level,notes` |
| Tutors | `tutor_code,full_name,email,phone,expertise,compensation_basis` |
| Services | `service_code,name,description,subject_name,grade_level,default_price,billing_unit` |
| Class groups | `group_code,name,service_code,tutor_code,meeting_days,start_time,end_time,delivery_mode,capacity` |

Import services and tutors before class groups. Class-group service/tutor codes must already exist. `meeting_days` is a comma-separated list of ISO weekdays (1=Monday through 7=Sunday). `delivery_mode` is `in_person`, `online` or `hybrid`. Time values use 24-hour `HH:MM`; provide both start and end or neither.

## Import controls

- One CSV per entity and division. Do not combine Supplier Alkes and CADAS rows.
- The API calculates the source SHA-256 and canonical row SHA-256. Replaying the same file/entity returns the existing batch.
- Missing required values, unknown columns, invalid types, missing references and duplicate natural keys are reported. Rejected rows remain staged and are not applied.
- Apply is a separate action and requires the division administrator role.
- Supplier/customer apply enqueues an idempotent Odoo partner-master event. It does not post invoices, payments, journals or tax.
- No opening inventory or financial balance is created by these templates. Opening stock, if ever required, must be a separately authorized and audited process.
