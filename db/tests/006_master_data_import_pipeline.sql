BEGIN;
DO $$
DECLARE div_id uuid;
DECLARE batch_id uuid;
DECLARE row_id uuid;
DECLARE report_id uuid;
BEGIN
 SELECT id INTO div_id FROM core.divisions WHERE code='supplier_alkes';
 INSERT INTO integration.master_import_batches(division_id,target_entity,source_filename,source_sha256,
  source_size_bytes,row_count,created_by_subject)
 VALUES(div_id,'supplier','suppliers.csv',repeat('b',64),128,2,'ci-test') RETURNING id INTO batch_id;
 INSERT INTO integration.master_import_rows(division_id,batch_id,row_number,natural_key,payload,row_sha256)
 VALUES(div_id,batch_id,1,'SUP-001','{"supplier_code":"SUP-001","legal_name":"CI Supplier"}'::jsonb,repeat('c',64))
 RETURNING id INTO row_id;
 UPDATE integration.master_import_rows SET status='rejected' WHERE id=row_id;
 INSERT INTO integration.master_import_rejections(division_id,import_row_id,rejection_code,field_name,message)
 VALUES(div_id,row_id,'REQUIRED_FIELD','legal_name','Legal name is required');
 INSERT INTO integration.master_import_reports(division_id,batch_id,report_type,total_rows,accepted_rows,
  rejected_rows,duplicate_rows,applied_rows,report_payload,report_sha256,generated_by_subject)
 VALUES(div_id,batch_id,'validation',2,1,1,0,0,
  '{"accepted":1,"rejected":1,"errors":[{"row":1,"field":"legal_name"}]}'::jsonb,repeat('d',64),'ci-test')
 RETURNING id INTO report_id;
 UPDATE integration.master_import_batches SET status='validated',validated_at=now() WHERE id=batch_id;
 IF NOT EXISTS(SELECT 1 FROM integration.master_import_rejections WHERE id IS NOT NULL AND import_row_id=row_id) THEN
  RAISE EXCEPTION 'Rejected import row lacks rejection report detail';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM integration.master_import_reports WHERE id=report_id AND rejected_rows=1) THEN
  RAISE EXCEPTION 'Import validation report missing';
 END IF;
END $$;
ROLLBACK;
