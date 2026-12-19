CREATE INDEX IF NOT EXISTS operation_events_drift_scan_run_idx
ON arranger_metadata.operation_events (correlation_id, occurred_at)
WHERE event_type IN ('terraform.started', 'terraform.finished')
  AND payload @> '{"scan": "drift"}'
  AND correlation_id IS NOT NULL;
