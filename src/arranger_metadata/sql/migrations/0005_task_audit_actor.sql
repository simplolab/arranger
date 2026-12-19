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
CREATE INDEX IF NOT EXISTS task_invocations_aws_caller_arn_idx
ON arranger_metadata.task_invocations (aws_caller_arn);
