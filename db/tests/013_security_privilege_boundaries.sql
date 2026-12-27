DO $$
DECLARE
    role_name text;
BEGIN
    IF has_table_privilege(
        'lumivara_supplier_alkes_runtime', 'core.audit_events', 'UPDATE'
    ) OR has_table_privilege(
        'lumivara_cadas_runtime', 'core.audit_events', 'UPDATE'
    ) THEN
        RAISE EXCEPTION 'Division runtime roles must not update immutable audit events';
    END IF;

    IF NOT has_table_privilege(
        'lumivara_supplier_alkes_runtime', 'core.audit_events', 'INSERT'
    ) OR NOT has_table_privilege(
        'lumivara_cadas_runtime', 'core.audit_events', 'INSERT'
    ) THEN
        RAISE EXCEPTION 'Division runtime roles must retain audit event insertion';
    END IF;

    IF NOT has_table_privilege(
        'lumivara_owner_readonly', 'core.audit_events', 'SELECT'
    ) OR has_table_privilege(
        'lumivara_owner_readonly', 'core.audit_events', 'UPDATE'
    ) THEN
        RAISE EXCEPTION 'Owner read-only role must retain SELECT only on audit events';
    END IF;

    FOREACH role_name IN ARRAY ARRAY[
        'lumivara_owner_auth_login',
        'lumivara_owner_auth_runtime'
    ] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            IF has_table_privilege(
                role_name, 'auth.owner_mfa_credentials', 'SELECT'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_credentials', 'INSERT'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_credentials', 'UPDATE'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_credentials', 'DELETE'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_recovery_codes', 'SELECT'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_recovery_codes', 'INSERT'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_recovery_codes', 'UPDATE'
            ) OR has_table_privilege(
                role_name, 'auth.owner_mfa_recovery_codes', 'DELETE'
            ) THEN
                RAISE EXCEPTION 'Legacy TOTP tables must not be accessible to %', role_name;
            END IF;
        END IF;
    END LOOP;

    IF NOT has_table_privilege(
        'lumivara_owner_auth_runtime', 'core.app_users', 'SELECT'
    ) OR NOT has_table_privilege(
        'lumivara_owner_auth_runtime', 'core.division_memberships', 'SELECT'
    ) OR NOT has_table_privilege(
        'lumivara_owner_auth_runtime', 'core.divisions', 'SELECT'
    ) THEN
        RAISE EXCEPTION 'Owner Auth runtime must retain required Owner membership reads';
    END IF;
END;
$$;
