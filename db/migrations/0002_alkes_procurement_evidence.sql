BEGIN;
CREATE TABLE alkes.purchase_orders (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 po_number text NOT NULL, supplier_id uuid NOT NULL, order_date date NOT NULL DEFAULT CURRENT_DATE,
 expected_delivery_date date, status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','submitted','cancelled','closed')),
 currency_code char(3) NOT NULL DEFAULT 'IDR', supplier_quote_reference text, notes text, submitted_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,po_number), UNIQUE(division_id,id),
 FOREIGN KEY(division_id,supplier_id) REFERENCES alkes.suppliers(division_id,id) ON DELETE RESTRICT,
 CHECK(expected_delivery_date IS NULL OR expected_delivery_date>=order_date),
 CHECK((status='submitted' AND submitted_at IS NOT NULL) OR status<>'submitted')
);
CREATE TABLE alkes.purchase_order_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, purchase_order_id uuid NOT NULL,
 line_no integer NOT NULL CHECK(line_no>0), product_id uuid NOT NULL, uom_id uuid NOT NULL,
 ordered_qty numeric(18,4) NOT NULL CHECK(ordered_qty>0), unit_price numeric(18,2) NOT NULL DEFAULT 0 CHECK(unit_price>=0),
 notes text, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,purchase_order_id,line_no), UNIQUE(division_id,purchase_order_id,id),
 FOREIGN KEY(division_id,purchase_order_id) REFERENCES alkes.purchase_orders(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,product_id) REFERENCES alkes.products(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,uom_id) REFERENCES alkes.units_of_measure(division_id,id) ON DELETE RESTRICT
);
CREATE TABLE alkes.grn_staging (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, grn_number text NOT NULL,
 purchase_order_id uuid NOT NULL, status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','submitted','cancelled')),
 delivery_note_object_key text, delivery_note_sha256 char(64), received_at timestamptz NOT NULL DEFAULT now(),
 received_by_subject text NOT NULL, discrepancy_notes text, submitted_at timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,grn_number), UNIQUE(division_id,id),
 FOREIGN KEY(division_id,purchase_order_id) REFERENCES alkes.purchase_orders(division_id,id) ON DELETE RESTRICT,
 CHECK(delivery_note_sha256 IS NULL OR delivery_note_sha256 ~ '^[0-9a-f]{64}$'),
 CHECK((status='submitted' AND submitted_at IS NOT NULL AND delivery_note_object_key IS NOT NULL AND delivery_note_sha256 IS NOT NULL) OR status<>'submitted')
);
CREATE TABLE alkes.grn_staging_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, grn_staging_id uuid NOT NULL,
 purchase_order_id uuid NOT NULL, purchase_order_line_id uuid NOT NULL, received_qty numeric(18,4) NOT NULL CHECK(received_qty>0),
 supplier_batch_no text, expiry_date date, serial_numbers text[] NOT NULL DEFAULT ARRAY[]::text[],
 inspection_status text NOT NULL DEFAULT 'pending_inspection' CHECK(inspection_status='pending_inspection'),
 discrepancy_reason text, evidence_object_key text, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,grn_staging_id,id),
 FOREIGN KEY(division_id,grn_staging_id) REFERENCES alkes.grn_staging(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,purchase_order_id,purchase_order_line_id)
  REFERENCES alkes.purchase_order_lines(division_id,purchase_order_id,id) ON DELETE RESTRICT,
 CHECK(expiry_date IS NULL OR expiry_date>=CURRENT_DATE),
 CHECK(cardinality(serial_numbers)=0 OR array_position(serial_numbers,NULL) IS NULL)
);
CREATE OR REPLACE FUNCTION alkes.validate_grn_staging_line()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE tracking_batch boolean; DECLARE tracking_serial boolean;
BEGIN
 SELECT p.requires_batch,p.requires_serial INTO tracking_batch,tracking_serial
 FROM alkes.purchase_order_lines pol JOIN alkes.products p ON p.division_id=pol.division_id AND p.id=pol.product_id
 WHERE pol.division_id=NEW.division_id AND pol.purchase_order_id=NEW.purchase_order_id AND pol.id=NEW.purchase_order_line_id;
 IF NOT EXISTS(
  SELECT 1 FROM alkes.grn_staging gs
  WHERE gs.division_id=NEW.division_id AND gs.id=NEW.grn_staging_id
    AND gs.purchase_order_id=NEW.purchase_order_id AND gs.status='draft'
 ) THEN
  RAISE EXCEPTION 'GRN line PO must match a draft GRN header';
 END IF;
 IF tracking_batch IS NULL THEN RAISE EXCEPTION 'GRN line does not resolve to a valid product'; END IF;
 IF tracking_batch AND (NULLIF(btrim(NEW.supplier_batch_no),'') IS NULL OR NEW.expiry_date IS NULL) THEN
  RAISE EXCEPTION 'Batch-tracked product requires batch number and expiry date';
 END IF;
 IF tracking_serial THEN
  IF NEW.received_qty<>trunc(NEW.received_qty) THEN RAISE EXCEPTION 'Serial quantity must be a whole number'; END IF;
  IF cardinality(NEW.serial_numbers)<>NEW.received_qty::integer THEN RAISE EXCEPTION 'Serial count must equal received quantity'; END IF;
  IF (SELECT count(DISTINCT sn) FROM unnest(NEW.serial_numbers) AS sn)<>cardinality(NEW.serial_numbers) THEN
   RAISE EXCEPTION 'Duplicate serial numbers in GRN staging line';
  END IF;
 ELSIF cardinality(NEW.serial_numbers)>0 THEN RAISE EXCEPTION 'Serial numbers supplied for non-serial-tracked product';
 END IF;
 IF NEW.expiry_date IS NOT NULL AND NEW.expiry_date<CURRENT_DATE THEN RAISE EXCEPTION 'Expired batch cannot enter ordinary receipt staging'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_validate_grn_staging_line BEFORE INSERT OR UPDATE ON alkes.grn_staging_lines
FOR EACH ROW EXECUTE FUNCTION alkes.validate_grn_staging_line();
CREATE TABLE alkes.customer_qualification_evidence (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 customer_name text NOT NULL, evidence_type text NOT NULL, reference_number text, object_key text NOT NULL,
 issue_date date, expiry_date date, review_status text NOT NULL DEFAULT 'pending_review'
 CHECK(review_status IN ('pending_review','verified','rejected')), reviewed_by_subject text, reviewed_at timestamptz,
 review_notes text, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(expiry_date IS NULL OR issue_date IS NULL OR expiry_date>=issue_date),
 CHECK((review_status='pending_review' AND reviewed_at IS NULL) OR
 (review_status IN ('verified','rejected') AND reviewed_at IS NOT NULL AND reviewed_by_subject IS NOT NULL)),
 CHECK(review_status<>'rejected' OR NULLIF(btrim(review_notes),'') IS NOT NULL)
);
CREATE TABLE alkes.sales_document_intake (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 customer_name text NOT NULL, document_type text NOT NULL CHECK(document_type IN ('purchase_order','sales_order','surat_pesanan','quotation_request')),
 source_object_key text NOT NULL, source_sha256 char(64) NOT NULL CHECK(source_sha256 ~ '^[0-9a-f]{64}$'),
 extracted_payload jsonb NOT NULL DEFAULT '{}'::jsonb, review_state text NOT NULL DEFAULT 'pending_review'
 CHECK(review_state IN ('pending_review','verified','rejected')), reviewed_by_subject text, reviewed_at timestamptz,
 review_notes text, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK((review_state='pending_review' AND reviewed_at IS NULL) OR
 (review_state IN ('verified','rejected') AND reviewed_at IS NOT NULL AND reviewed_by_subject IS NOT NULL)),
 CHECK(review_state<>'rejected' OR NULLIF(btrim(review_notes),'') IS NOT NULL)
);

CREATE OR REPLACE FUNCTION alkes.guard_purchase_order_line()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE parent_status text;
BEGIN
 SELECT status INTO parent_status FROM alkes.purchase_orders
 WHERE division_id=NEW.division_id AND id=NEW.purchase_order_id;
 IF parent_status IS DISTINCT FROM 'draft' THEN
  RAISE EXCEPTION 'Purchase order lines can only be changed while the PO is draft';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_purchase_order_line
BEFORE INSERT OR UPDATE ON alkes.purchase_order_lines
FOR EACH ROW EXECUTE FUNCTION alkes.guard_purchase_order_line();

CREATE OR REPLACE FUNCTION alkes.guard_purchase_order_header()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='INSERT' THEN
  IF NEW.status<>'draft' THEN RAISE EXCEPTION 'Purchase orders must be created as draft'; END IF;
 ELSE
  IF OLD.status IN ('cancelled','closed') AND NEW IS DISTINCT FROM OLD THEN
   RAISE EXCEPTION 'Cancelled or closed purchase orders are terminal';
  END IF;
  IF OLD.status='draft' AND NEW.status NOT IN ('draft','submitted','cancelled') THEN
   RAISE EXCEPTION 'Invalid purchase order state transition';
  END IF;
  IF OLD.status='submitted' AND NEW.status NOT IN ('submitted','closed','cancelled') THEN
   RAISE EXCEPTION 'Invalid purchase order state transition';
  END IF;
  IF OLD.status<>'draft' AND
   (NEW.po_number,NEW.supplier_id,NEW.order_date,NEW.expected_delivery_date,NEW.currency_code,
    NEW.supplier_quote_reference,NEW.notes)
   IS DISTINCT FROM
   (OLD.po_number,OLD.supplier_id,OLD.order_date,OLD.expected_delivery_date,OLD.currency_code,
    OLD.supplier_quote_reference,OLD.notes) THEN
   RAISE EXCEPTION 'Submitted purchase order commercial fields are immutable';
  END IF;
 END IF;
 IF NEW.status='submitted' THEN
  IF NEW.submitted_at IS NULL OR NOT EXISTS(
   SELECT 1 FROM alkes.purchase_order_lines WHERE division_id=NEW.division_id AND purchase_order_id=NEW.id
  ) THEN RAISE EXCEPTION 'Purchase order requires lines and submitted timestamp'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_purchase_order_header
BEFORE INSERT OR UPDATE ON alkes.purchase_orders
FOR EACH ROW EXECUTE FUNCTION alkes.guard_purchase_order_header();

CREATE OR REPLACE FUNCTION alkes.guard_grn_staging_header()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE po_status text;
BEGIN
 IF TG_OP='INSERT' AND NEW.status<>'draft' THEN
  RAISE EXCEPTION 'GRN staging must be created as draft';
 END IF;
 IF TG_OP='UPDATE' AND OLD.status<>'draft' THEN
  IF OLD.status IN ('submitted','cancelled') AND NEW.status NOT IN (OLD.status,'cancelled') THEN
   RAISE EXCEPTION 'Invalid GRN staging state transition';
  END IF;
  IF (NEW.grn_number,NEW.purchase_order_id,NEW.received_by_subject,NEW.received_at)
   IS DISTINCT FROM (OLD.grn_number,OLD.purchase_order_id,OLD.received_by_subject,OLD.received_at) THEN
   RAISE EXCEPTION 'Submitted GRN header identity and receipt facts are immutable';
  END IF;
 END IF;
 IF NEW.status='submitted' THEN
  SELECT status INTO po_status FROM alkes.purchase_orders
   WHERE division_id=NEW.division_id AND id=NEW.purchase_order_id;
  IF po_status IS DISTINCT FROM 'submitted' THEN
   RAISE EXCEPTION 'GRN can only be submitted against a submitted purchase order';
  END IF;
  IF NEW.submitted_at IS NULL OR NEW.delivery_note_object_key IS NULL OR NEW.delivery_note_sha256 IS NULL THEN
   RAISE EXCEPTION 'Submitted GRN requires delivery note object and SHA-256';
  END IF;
  IF NOT EXISTS(SELECT 1 FROM alkes.grn_staging_lines
    WHERE division_id=NEW.division_id AND grn_staging_id=NEW.id) THEN
   RAISE EXCEPTION 'GRN requires at least one receiving line';
  END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_grn_staging_header
BEFORE INSERT OR UPDATE ON alkes.grn_staging
FOR EACH ROW EXECUTE FUNCTION alkes.guard_grn_staging_header();

CREATE INDEX idx_alkes_po_supplier_status ON alkes.purchase_orders(division_id,supplier_id,status);
CREATE INDEX idx_alkes_po_lines_product ON alkes.purchase_order_lines(division_id,product_id);
CREATE INDEX idx_alkes_grn_po_status ON alkes.grn_staging(division_id,purchase_order_id,status);
CREATE INDEX idx_alkes_grn_line_po_line ON alkes.grn_staging_lines(division_id,purchase_order_id,purchase_order_line_id);
CREATE INDEX idx_alkes_qualification_review ON alkes.customer_qualification_evidence(division_id,review_status);
CREATE INDEX idx_alkes_sales_intake_review ON alkes.sales_document_intake(division_id,review_state);
DO $$
DECLARE t text; policy_expr text;
BEGIN
 FOREACH t IN ARRAY ARRAY['alkes.purchase_orders','alkes.purchase_order_lines','alkes.grn_staging',
 'alkes.grn_staging_lines','alkes.customer_qualification_evidence','alkes.sales_document_intake'] LOOP
  EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',t);
  policy_expr := $policy$ current_user='lumivara_supplier_alkes_runtime'
   AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes') $policy$;
  EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING (%s) WITH CHECK (%s)',t,policy_expr,policy_expr);
  EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user=%L)',t,'lumivara_owner_readonly');
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON alkes.purchase_orders,alkes.purchase_order_lines,alkes.grn_staging,
 alkes.grn_staging_lines,alkes.customer_qualification_evidence,alkes.sales_document_intake TO lumivara_supplier_alkes_runtime;
GRANT SELECT ON alkes.purchase_orders,alkes.purchase_order_lines,alkes.grn_staging,
 alkes.grn_staging_lines,alkes.customer_qualification_evidence,alkes.sales_document_intake TO lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256) VALUES('0002_alkes_procurement_evidence','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
