-- Still-failing counts at scan time, the same three kinds Findings lists.
-- Drift is counted from the scan results in process, not here.
-- Window matches arranger-view-api ACTIVITY_WINDOW (90 days).
--
-- Terraform: catalog tenant+stack whose last mutating terraform failed.
-- Kubernetes: distinct namespaces whose last mutating apply failed.
-- Tests: distinct namespaces whose last finished test run failed.
-- A command rejected at validation does not count, same as the lamps.
SELECT
    (
        SELECT count(*)
        FROM (
            SELECT DISTINCT t.tenant, s.id AS stack
            FROM arranger_metadata.terraform_stacks s
            CROSS JOIN LATERAL jsonb_array_elements_text(
                coalesce(s.deployed_in_tenants, '[]'::jsonb)
            ) AS t(tenant)
            WHERE s.is_active
        ) AS pairs
        JOIN LATERAL (
            SELECT status
            FROM arranger_metadata.operation_events
            WHERE event_type IN ('terraform.started', 'terraform.finished')
              AND coalesce(payload->>'action', '') NOT IN ('diff', 'synth', 'validate', 'init')
              AND coalesce(payload->>'failure_stage', '') <> 'validation'
              AND NOT EXISTS (
                  SELECT 1
                  FROM arranger_metadata.operation_events rejected
                  WHERE rejected.operation_id = operation_events.operation_id
                    AND rejected.payload->>'failure_stage' = 'validation'
              )
              AND payload->>'tenant' = pairs.tenant
              AND payload->>'stack' = pairs.stack
            ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
            LIMIT 1
        ) AS mutating ON TRUE
        WHERE mutating.status = 'failed'
    ) AS findings_terraform,
    (
        WITH scoped AS (
            SELECT operation_id, status, occurred_at, inserted_at, event_id,
                   payload->'services' AS services,
                   payload->'manifest_state_records' AS records,
                   payload->>'environment' AS environment
            FROM arranger_metadata.operation_events
            WHERE event_type IN (
                    'build.started', 'build.finished',
                    'deployment.started', 'deployment.finished',
                    'terraform.started', 'terraform.finished',
                    'test.started', 'test.finished',
                    'manual.started', 'manual.finished'
                )
              AND occurred_at > now() - INTERVAL '90 days'
              AND (payload ? 'services' OR payload ? 'manifest_state_records')
              AND coalesce(payload->>'environment', '') <> ''
              AND coalesce(payload->>'action', '') NOT IN ('diff', 'generate', 'checksum')
              AND coalesce(payload->>'failure_stage', '') <> 'validation'
              AND NOT EXISTS (
                  SELECT 1
                  FROM arranger_metadata.operation_events rejected
                  WHERE rejected.operation_id = operation_events.operation_id
                    AND rejected.payload->>'failure_stage' = 'validation'
              )
        ), named AS MATERIALIZED (
            SELECT environment, operation_id, status, occurred_at, inserted_at,
                   event_id, service
            FROM scoped
            CROSS JOIN LATERAL (
                SELECT btrim(value) AS service
                FROM jsonb_array_elements_text(
                    CASE
                        WHEN jsonb_typeof(services) = 'array'
                        THEN services
                        ELSE '[]'::jsonb
                    END
                ) AS value
                UNION ALL
                SELECT btrim(part)
                FROM unnest(
                    string_to_array(
                        CASE
                            WHEN jsonb_typeof(services) = 'string'
                            THEN regexp_replace(services #>> '{}', '\s', '', 'g')
                            ELSE ''
                        END,
                        ','
                    )
                ) AS part
                UNION ALL
                SELECT record->>'service'
                FROM jsonb_array_elements(
                    CASE
                        WHEN jsonb_typeof(records) = 'array'
                        THEN records
                        ELSE '[]'::jsonb
                    END
                ) AS record
            ) AS names(service)
            WHERE coalesce(service, '') <> ''
              AND service NOT IN ('all-services', 'namespace', '_index')
        ), latest AS (
            SELECT DISTINCT ON (environment, service)
                   environment, status
            FROM named
            ORDER BY environment, service, occurred_at DESC, inserted_at DESC,
                     event_id DESC
        )
        SELECT count(DISTINCT environment)
        FROM latest
        WHERE status = 'failed'
    ) AS findings_kubernetes,
    (
        SELECT count(DISTINCT environment)
        FROM (
            SELECT DISTINCT ON (payload->>'environment', payload->>'selector')
                   payload->>'environment' AS environment,
                   status
            FROM arranger_metadata.operation_events
            WHERE event_type = 'test.finished'
              AND occurred_at > now() - INTERVAL '90 days'
              AND coalesce(payload->>'environment', '') <> ''
              AND coalesce(payload->>'selector', '') <> ''
            ORDER BY payload->>'environment', payload->>'selector',
                     occurred_at DESC, inserted_at DESC, event_id DESC
        ) AS latest
        WHERE status = 'failed'
    ) AS findings_tests;
