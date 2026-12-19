CREATE INDEX IF NOT EXISTS operation_events_invocation_id_idx
ON arranger_metadata.operation_events
    ((execution->>'invocation_id'), operation_id)
WHERE (execution->>'invocation_id') IS NOT NULL;
