CREATE TABLE IF NOT EXISTS arranger_metadata.environment_labels (
    environment_name TEXT PRIMARY KEY,
    labels JSONB NOT NULL DEFAULT '{"owned_by": "devops"}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by TEXT,
    CONSTRAINT environment_labels_is_object CHECK (jsonb_typeof(labels) = 'object')
);

-- statement
CREATE INDEX IF NOT EXISTS environment_labels_labels_gin_idx
ON arranger_metadata.environment_labels USING GIN (labels);
