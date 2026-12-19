INSERT INTO arranger_metadata.terraform_stacks (
    id,
    class_name,
    module,
    description,
    category,
    provider_kind,
    depends_on,
    deployed_in_tenants,
    source_file,
    tf_invoke,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (
    %s, %s, %s, %s, %s, %s,
    %s::jsonb, %s::jsonb, %s, %s::jsonb,
    TRUE, now(), NULL
)
ON CONFLICT (id) DO UPDATE SET
    class_name = EXCLUDED.class_name,
    module = EXCLUDED.module,
    description = EXCLUDED.description,
    category = EXCLUDED.category,
    provider_kind = EXCLUDED.provider_kind,
    depends_on = EXCLUDED.depends_on,
    deployed_in_tenants = EXCLUDED.deployed_in_tenants,
    source_file = EXCLUDED.source_file,
    tf_invoke = EXCLUDED.tf_invoke,
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
