INSERT INTO arranger_metadata.task_invocations (
    invocation_id,
    task_name,
    status,
    started_at,
    finished_at,
    duration_ms,
    error,
    os_user,
    aws_profile,
    aws_access_key_id,
    aws_caller_account,
    aws_caller_arn,
    aws_caller_user_id,
    execution
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s,
    %s::jsonb
)
ON CONFLICT (invocation_id) DO NOTHING;
