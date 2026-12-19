INSERT INTO arranger_metadata.operation_events (
    event_id,
    operation_id,
    correlation_id,
    event_type,
    status,
    occurred_at,
    schema_version,
    execution,
    payload
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb)
ON CONFLICT (event_id) DO NOTHING;
