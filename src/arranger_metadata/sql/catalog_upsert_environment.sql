INSERT INTO arranger_metadata.environments (
    name,
    tenant,
    cluster_base,
    auto_deploy,
    config_file,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (%s, %s, %s, %s, %s, TRUE, now(), NULL)
ON CONFLICT (name) DO UPDATE SET
    tenant = EXCLUDED.tenant,
    cluster_base = EXCLUDED.cluster_base,
    auto_deploy = EXCLUDED.auto_deploy,
    config_file = EXCLUDED.config_file,
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
