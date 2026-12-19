CREATE INDEX IF NOT EXISTS operation_events_trace_id_idx
ON arranger_metadata.operation_events
    ((execution->>'trace_id'), occurred_at, inserted_at, event_id)
WHERE (execution->>'trace_id') IS NOT NULL;

-- statement
CREATE INDEX IF NOT EXISTS task_invocations_trace_id_idx
ON arranger_metadata.task_invocations
    ((execution->>'trace_id'), started_at, invocation_id)
WHERE (execution->>'trace_id') IS NOT NULL;
