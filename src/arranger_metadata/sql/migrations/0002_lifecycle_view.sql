CREATE OR REPLACE VIEW arranger_metadata.operation_lifecycle AS
SELECT DISTINCT ON (operation_id)
    operation_id,
    event_type,
    status,
    occurred_at,
    execution,
    payload
FROM arranger_metadata.operation_events
ORDER BY
    operation_id,
    occurred_at DESC,
    CASE
        WHEN status IN ('succeeded', 'failed') THEN 1
        ELSE 0
    END DESC,
    inserted_at DESC,
    event_id DESC;
