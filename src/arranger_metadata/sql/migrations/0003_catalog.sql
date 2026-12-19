CREATE TABLE IF NOT EXISTS arranger_metadata.tenants (
    name TEXT PRIMARY KEY,
    aws_account_id TEXT,
    aws_region TEXT,
    cluster_name TEXT,
    cluster_type TEXT,
    description TEXT,
    domains JSONB,
    tf_config_class TEXT,
    tf_tier TEXT,
    tf_stacks JSONB,
    tf_inventory JSONB,
    tf_versions JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.environments (
    name TEXT PRIMARY KEY,
    tenant TEXT,
    cluster_base TEXT,
    auto_deploy BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.services (
    name TEXT PRIMARY KEY,
    class_name TEXT,
    module TEXT,
    service_type TEXT,
    pattern TEXT,
    description TEXT,
    aliases JSONB,
    deployed_in_tenants JSONB,
    dependency_checks JSONB,
    source_file TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.service_repos (
    service_name TEXT NOT NULL,
    repo_name TEXT NOT NULL,
    gitlab_project TEXT,
    gitlab_url TEXT,
    image JSONB,
    migrations_image JSONB,
    aux_images JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (service_name, repo_name)
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.service_environment_map (
    service_name TEXT NOT NULL,
    environment_name TEXT NOT NULL,
    tenant_name TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (service_name, environment_name)
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.dependencies (
    service_a TEXT NOT NULL,
    service_b TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    source TEXT NOT NULL,
    cluster TEXT NOT NULL DEFAULT '',
    environment TEXT NOT NULL DEFAULT '',
    static_target TEXT NOT NULL DEFAULT '',
    probe_module TEXT NOT NULL DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (
        service_a,
        service_b,
        relation_type,
        source,
        cluster,
        environment,
        static_target,
        probe_module
    )
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.terraform_tiers (
    name TEXT PRIMARY KEY,
    talos_version TEXT,
    kubernetes_version TEXT,
    opennebula_frontend_vip TEXT,
    default_ceph_csi_backend TEXT,
    tenants JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.terraform_stacks (
    id TEXT PRIMARY KEY,
    class_name TEXT,
    module TEXT,
    description TEXT,
    category TEXT,
    provider_kind TEXT,
    depends_on JSONB,
    deployed_in_tenants JSONB,
    source_file TEXT,
    tf_invoke JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.terraform_stack_dependencies (
    stack_a TEXT NOT NULL,
    stack_b TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    source TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (stack_a, stack_b, relation_type, source)
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.ceph_clusters (
    name TEXT PRIMARY KEY,
    description TEXT,
    region TEXT,
    fsid TEXT,
    monitors JSONB,
    rbd_pools JSONB,
    cephfs_filesystems JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.grafana_folders (
    name TEXT PRIMARY KEY,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.grafana_dashboards (
    folder_name TEXT NOT NULL,
    name TEXT NOT NULL,
    source TEXT,
    url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (folder_name, name)
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.catalog_syncs (
    sync_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    arranger_git_sha TEXT,
    arranger_git_ref TEXT,
    generated_at TIMESTAMPTZ,
    generator TEXT,
    tenant_count INTEGER NOT NULL,
    environment_count INTEGER NOT NULL,
    service_count INTEGER NOT NULL,
    service_environment_count INTEGER NOT NULL,
    service_repo_count INTEGER NOT NULL,
    dependency_count INTEGER NOT NULL,
    terraform_tier_count INTEGER NOT NULL,
    terraform_stack_count INTEGER NOT NULL,
    terraform_stack_dependency_count INTEGER NOT NULL,
    ceph_cluster_count INTEGER NOT NULL,
    grafana_folder_count INTEGER NOT NULL,
    grafana_dashboard_count INTEGER NOT NULL,
    rollback_slack_template TEXT,
    warnings JSONB,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- statement
CREATE INDEX IF NOT EXISTS service_environment_map_environment_idx
ON arranger_metadata.service_environment_map (environment_name);

-- statement
CREATE INDEX IF NOT EXISTS dependencies_service_b_idx
ON arranger_metadata.dependencies (service_b);

-- statement
CREATE INDEX IF NOT EXISTS terraform_stack_dependencies_stack_b_idx
ON arranger_metadata.terraform_stack_dependencies (stack_b);
