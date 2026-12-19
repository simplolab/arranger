INSERT INTO arranger_metadata.service_environment_map (
    service_name,
    environment_name,
    tenant_name,
    image_name,
    config_file,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (%s, %s, %s, %s, %s, TRUE, now(), NULL)
ON CONFLICT (service_name, environment_name) DO UPDATE SET
    tenant_name = EXCLUDED.tenant_name,
    image_name = EXCLUDED.image_name,
    config_file = EXCLUDED.config_file,
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
