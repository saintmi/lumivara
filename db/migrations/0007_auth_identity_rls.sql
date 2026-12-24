BEGIN;
ALTER TABLE core.app_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.app_users FORCE ROW LEVEL SECURITY;
CREATE POLICY app_user_division_scope ON core.app_users FOR SELECT
 USING (
  (current_user='lumivara_supplier_alkes_runtime' AND EXISTS(
   SELECT 1 FROM core.division_memberships m JOIN core.divisions d ON d.id=m.division_id
   WHERE m.user_id=app_users.id AND d.code='supplier_alkes'))
  OR
  (current_user='lumivara_cadas_runtime' AND EXISTS(
   SELECT 1 FROM core.division_memberships m JOIN core.divisions d ON d.id=m.division_id
   WHERE m.user_id=app_users.id AND d.code='cadas'))
 );
CREATE POLICY app_user_owner_read ON core.app_users FOR SELECT
 USING(current_user='lumivara_owner_readonly');
GRANT SELECT ON core.app_users TO lumivara_supplier_alkes_runtime,
 lumivara_cadas_runtime,lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0007_auth_identity_rls','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
