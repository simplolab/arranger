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
CREATE INDEX IF NOT EXISTS task_invocations_task_name_finished_idx
ON arranger_metadata.task_invocations (task_name, finished_at DESC);

-- statement
CREATE INDEX IF NOT EXISTS task_invocations_finished_idx
ON arranger_metadata.task_invocations (finished_at DESC);

-- statement
CREATE INDEX IF NOT EXISTS task_invocations_aws_caller_arn_idx
ON arranger_metadata.task_invocations (aws_caller_arn);
