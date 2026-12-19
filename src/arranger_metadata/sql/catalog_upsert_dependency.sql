INSERT INTO arranger_metadata.dependencies (
    service_a,
    service_b,
    relation_type,
    source,
    cluster,
    environment,
    static_target,
    probe_module,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE, now(), NULL)
ON CONFLICT (
    service_a,
    service_b,
    relation_type,
    source,
    cluster,
    environment,
    static_target,
    probe_module
) DO UPDATE SET
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
