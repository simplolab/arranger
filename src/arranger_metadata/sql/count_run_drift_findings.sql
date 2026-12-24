SELECT count(*)
FROM (
    SELECT DISTINCT payload->>'tenant', payload->>'stack'
    FROM arranger_metadata.operation_events
    WHERE event_type IN ('terraform.started', 'terraform.finished')
      AND payload @> '{"scan": "drift"}'
      AND correlation_id = %s
      AND event_type = 'terraform.finished'
      AND payload->>'scan_status' IN ('drift', 'error')
) AS drifted;
