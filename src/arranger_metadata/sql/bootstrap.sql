CREATE SCHEMA IF NOT EXISTS arranger_metadata;

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.operation_events (
    event_id TEXT PRIMARY KEY,
    operation_id TEXT NOT NULL,
    correlation_id TEXT,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('running', 'succeeded', 'failed')
    ),
    occurred_at TIMESTAMPTZ NOT NULL,
    schema_version INTEGER NOT NULL,
    execution JSONB NOT NULL,
    payload JSONB NOT NULL,
    inserted_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- statement
CREATE INDEX IF NOT EXISTS operation_events_operation_id_idx
ON arranger_metadata.operation_events (operation_id, occurred_at);

-- statement
CREATE INDEX IF NOT EXISTS operation_events_type_occurred_idx
ON arranger_metadata.operation_events (event_type, occurred_at DESC);

-- statement
CREATE INDEX IF NOT EXISTS operation_events_payload_gin_idx
ON arranger_metadata.operation_events USING GIN (payload);

-- statement
CREATE TABLE IF NOT EXISTS arranger_metadata.task_invocations (
    invocation_id TEXT PRIMARY KEY,
    task_name TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL,
    duration_ms INTEGER NOT NULL,
    error TEXT,
    os_user TEXT,
    aws_profile TEXT,
    aws_access_key_id TEXT,
    aws_caller_account TEXT,
    aws_caller_arn TEXT,
    aws_caller_user_id TEXT,
    execution JSONB NOT NULL,
    inserted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT task_invocations_status_check
        CHECK (status IN ('succeeded', 'failed'))
);

-- statement
-- CREATE TABLE IF NOT EXISTS does not add columns to an older table shape.
-- Ensure actor columns exist before indexes that reference them (and before
-- versioned migrations run).
ALTER TABLE arranger_metadata.task_invocations
    ADD COLUMN IF NOT EXISTS os_user TEXT;

-- statement
ALTER TABLE arranger_metadata.task_invocations
    ADD COLUMN IF NOT EXISTS aws_profile TEXT;

-- statement
ALTER TABLE arranger_metadata.task_invocations
    ADD COLUMN IF NOT EXISTS aws_access_key_id TEXT;

-- statement
ALTER TABLE arranger_metadata.task_invocations
    ADD COLUMN IF NOT EXISTS aws_caller_account TEXT;

-- statement
ALTER TABLE arranger_metadata.task_invocations
    ADD COLUMN IF NOT EXISTS aws_caller_arn TEXT;

-- statement
ALTER TABLE arranger_metadata.task_invocations
    ADD COLUMN IF NOT EXISTS aws_caller_user_id TEXT;

-- statement
CREATE INDEX IF NOT EXISTS task_invocations_task_name_finished_idx
ON arranger_metadata.task_invocations (task_name, finished_at DESC);

-- statement
CREATE INDEX IF NOT EXISTS task_invocations_finished_idx
ON arranger_metadata.task_invocations (finished_at DESC);

-- statement
CREATE INDEX IF NOT EXISTS task_invocations_aws_caller_arn_idx
ON arranger_metadata.task_invocations (aws_caller_arn);
