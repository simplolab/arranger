INSERT INTO arranger_metadata.tenants (
    name,
    aws_account_id,
    aws_region,
    cluster_name,
    cluster_type,
    description,
    domains,
    tf_config_class,
    tf_tier,
    tf_stacks,
    tf_inventory,
    tf_versions,
    network,
    is_active,
    last_synced_at,
    deleted_at
)
VALUES (
    %s, %s, %s, %s, %s, %s,
    %s::jsonb, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb,
    TRUE, now(), NULL
)
ON CONFLICT (name) DO UPDATE SET
    aws_account_id = EXCLUDED.aws_account_id,
    aws_region = EXCLUDED.aws_region,
    cluster_name = EXCLUDED.cluster_name,
    cluster_type = EXCLUDED.cluster_type,
    description = EXCLUDED.description,
    domains = EXCLUDED.domains,
    tf_config_class = EXCLUDED.tf_config_class,
    tf_tier = EXCLUDED.tf_tier,
    tf_stacks = EXCLUDED.tf_stacks,
    tf_inventory = EXCLUDED.tf_inventory,
    tf_versions = EXCLUDED.tf_versions,
    network = EXCLUDED.network,
    is_active = TRUE,
    last_synced_at = now(),
    deleted_at = NULL;
