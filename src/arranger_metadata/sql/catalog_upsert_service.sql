INSERT INTO arranger_metadata.services (
    name,
    class_name,
    module,
    service_type,
    pattern,
    description,
    aliases,
    deployed_in_tenants,
    dependency_checks,
    source_file,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (
    %s, %s, %s, %s, %s, %s,
    %s::jsonb, %s::jsonb, %s::jsonb, %s,
    TRUE, now(), NULL
)
ON CONFLICT (name) DO UPDATE SET
    class_name = EXCLUDED.class_name,
    module = EXCLUDED.module,
    service_type = EXCLUDED.service_type,
    pattern = EXCLUDED.pattern,
    description = EXCLUDED.description,
    aliases = EXCLUDED.aliases,
    deployed_in_tenants = EXCLUDED.deployed_in_tenants,
    dependency_checks = EXCLUDED.dependency_checks,
    source_file = EXCLUDED.source_file,
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
