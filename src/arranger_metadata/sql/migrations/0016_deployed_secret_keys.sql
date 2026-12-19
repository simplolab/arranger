-- Key names of secrets applied by aws-sops-secrets-manager-stack.
-- Values stay in AWS Secrets Manager. View-API only reads this table.
CREATE TABLE IF NOT EXISTS arranger_metadata.deployed_secret_keys (
    tenant TEXT NOT NULL,
    secret_name TEXT NOT NULL,
    keys JSONB NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant, secret_name)
);
