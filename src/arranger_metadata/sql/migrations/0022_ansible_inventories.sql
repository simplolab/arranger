-- One row per ansible/inventory/<name>.yml. `hosts` is [{name, address, port,
-- groups}]; no inventory variable is copied. A NetBox inventory is `dynamic`
-- and lists no hosts.
CREATE TABLE IF NOT EXISTS arranger_metadata.ansible_inventories (
    name TEXT PRIMARY KEY,
    description TEXT,
    dynamic BOOLEAN NOT NULL DEFAULT FALSE,
    groups JSONB NOT NULL DEFAULT '[]'::jsonb,
    hosts JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ
);
