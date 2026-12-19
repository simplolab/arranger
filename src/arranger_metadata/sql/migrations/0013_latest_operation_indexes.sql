CREATE INDEX IF NOT EXISTS operation_events_environment_latest_idx
ON arranger_metadata.operation_events
    ((payload->>'environment'), occurred_at DESC, inserted_at DESC, event_id DESC)
WHERE payload ? 'environment';

-- statement
CREATE INDEX IF NOT EXISTS operation_events_terraform_stack_idx
ON arranger_metadata.operation_events
    ((payload->>'tenant'), (payload->>'stack'), occurred_at DESC, inserted_at DESC, event_id DESC)
WHERE event_type IN ('terraform.started', 'terraform.finished');

-- statement
CREATE INDEX IF NOT EXISTS operation_events_terraform_stack_mutating_idx
ON arranger_metadata.operation_events
    ((payload->>'tenant'), (payload->>'stack'), occurred_at DESC, inserted_at DESC, event_id DESC)
WHERE event_type IN ('terraform.started', 'terraform.finished')
  AND coalesce(payload->>'action', '') <> 'diff';

-- statement
CREATE INDEX IF NOT EXISTS operation_events_stand_clock_idx
ON arranger_metadata.operation_events
    ((payload->>'environment'), occurred_at DESC, inserted_at DESC, event_id DESC)
WHERE event_type = 'deployment.finished'
  AND status = 'succeeded'
  AND payload->>'action' IN ('apply', 'delete');
