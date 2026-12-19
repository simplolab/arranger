CREATE INDEX IF NOT EXISTS operation_events_deployment_environment_idx
ON arranger_metadata.operation_events ((payload->>'environment'), occurred_at DESC)
WHERE event_type IN ('deployment.started', 'deployment.finished');
