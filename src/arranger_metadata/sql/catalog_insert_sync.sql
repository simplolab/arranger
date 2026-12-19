INSERT INTO arranger_metadata.catalog_syncs (
    arranger_git_sha,
    arranger_git_ref,
    generated_at,
    generator,
    tenant_count,
    environment_count,
    service_count,
    service_environment_count,
    service_repo_count,
    dependency_count,
    terraform_tier_count,
    terraform_stack_count,
    terraform_stack_dependency_count,
    ceph_cluster_count,
    grafana_folder_count,
    grafana_dashboard_count,
    kubernetes_cluster_count,
    rollback_slack_template,
    warnings,
    toolchain
)
VALUES (
    %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s::jsonb, %s::jsonb
)
RETURNING sync_id;
