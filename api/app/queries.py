"""SQL for the read model.

Every statement is schema-qualified: the default `search_path` does not include
`arranger_metadata`.
"""

SCHEMA = "arranger_metadata"

# Every `event_type` arranger's CHECK constraint allows
# (`operation_events_event_type_check`): `<kind>.started` and `<kind>.finished`.
# Journal reads name the types literally rather than `split_part(event_type, ...)`
# so Postgres can reach them through `(event_type, occurred_at DESC)`; a kind
# arranger adds there has to be added here too, or its events stop showing up.
EVENT_KINDS = ("build", "deployment", "terraform", "test", "manual", "ansible", "tool")

# The kinds Statistics and the red-service lamps read. An Ansible run names no
# stand or tenant, so it would count in the `other` layer; only the feed shows it.
STATISTICS_KINDS = ("build", "deployment", "terraform", "test", "manual")


def event_types(kinds: tuple[str, ...] | list[str], *phases: str) -> list[str]:
    return [f"{kind}.{phase}" for kind in kinds for phase in phases or ("started", "finished")]


def operation_event_types(kind: str | None) -> list[str]:
    """The `%(event_types)s` of the operations feed for its `kind` filter."""
    return event_types(EVENT_KINDS if kind is None else kind.split(","))


def _sql_list(values: list[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


_ALL_TYPES = _sql_list(event_types(STATISTICS_KINDS))
_FINISHED_TYPES = _sql_list(event_types(STATISTICS_KINDS, "finished"))
_DEPLOYMENT_TYPES = _sql_list(event_types(["deployment"]))
_TERRAFORM_TYPES = _sql_list(event_types(["terraform"]))
_ANSIBLE_TYPES = _sql_list(event_types(["ansible"]))

LATEST_SYNC = f"""
SELECT sync_id, arranger_git_sha, arranger_git_ref, generated_at, generator,
       tenant_count, environment_count, service_count, service_environment_count,
       service_repo_count, dependency_count, terraform_tier_count,
       terraform_stack_count, terraform_stack_dependency_count, ceph_cluster_count,
       grafana_folder_count, grafana_dashboard_count, kubernetes_cluster_count, rollback_slack_template,
       warnings, toolchain, synced_at
FROM {SCHEMA}.catalog_syncs
ORDER BY synced_at DESC
LIMIT 1
"""

# The JSONB fields are in the list, not just in the detail row: an importer
# reads all tenants at once. `tf_versions` is the Talos / Kubernetes pins,
# `network` is the addresses and cluster size. 25 rows — the payload stays trivial.
TENANTS = f"""
SELECT name, aws_account_id, aws_region, cluster_name, cluster_type, description,
       domains, tf_config_class, tf_tier, tf_stacks, tf_inventory, tf_versions,
       network, first_seen_at, last_synced_at
FROM {SCHEMA}.tenants
WHERE is_active
ORDER BY name
"""

TENANT = f"""
SELECT name, aws_account_id, aws_region, cluster_name, cluster_type, description,
       domains, tf_config_class, tf_tier, tf_stacks, tf_inventory, tf_versions,
       network, first_seen_at, last_synced_at
FROM {SCHEMA}.tenants
WHERE name = %(name)s AND is_active
"""

# Labels are operator-owned and live outside the catalog, so the join is soft and
# an environment nobody has labelled still answers with the documented default.
_LABEL_COLUMNS = """
       coalesce(l.labels, '{"owned_by": "devops"}'::jsonb) AS labels,
       l.updated_at AS labels_updated_at,
       l.updated_by AS labels_updated_by
"""

ENVIRONMENTS = f"""
SELECT e.name, e.tenant, e.cluster_base, e.auto_deploy, e.first_seen_at, e.last_synced_at,
       count(m.service_name) FILTER (WHERE m.is_active) AS service_count,
{_LABEL_COLUMNS}
FROM {SCHEMA}.environments e
LEFT JOIN {SCHEMA}.service_environment_map m ON m.environment_name = e.name
LEFT JOIN {SCHEMA}.environment_labels l ON l.environment_name = e.name
WHERE e.is_active AND (%(tenant)s::text IS NULL OR e.tenant = %(tenant)s)
GROUP BY e.name, e.tenant, e.cluster_base, e.auto_deploy, e.first_seen_at, e.last_synced_at,
         l.labels, l.updated_at, l.updated_by
ORDER BY e.tenant, e.name
"""

ENVIRONMENT = f"""
SELECT e.name, e.tenant, e.cluster_base, e.auto_deploy, e.first_seen_at, e.last_synced_at,
       count(m.service_name) FILTER (WHERE m.is_active) AS service_count,
{_LABEL_COLUMNS}
FROM {SCHEMA}.environments e
LEFT JOIN {SCHEMA}.service_environment_map m ON m.environment_name = e.name
LEFT JOIN {SCHEMA}.environment_labels l ON l.environment_name = e.name
WHERE e.name = %(name)s AND e.is_active
GROUP BY e.name, e.tenant, e.cluster_base, e.auto_deploy, e.first_seen_at, e.last_synced_at,
         l.labels, l.updated_at, l.updated_by
"""


# A rejected command writes a start with no failure_stage, then a finish that
# carries it. Dropping only the finish leaves the start, and an hour later the
# lamp treats that start as a stalled run. Skip the whole operation.
_NOT_A_REJECTED_COMMAND = f"""
      AND NOT EXISTS (
          SELECT 1
          FROM {SCHEMA}.operation_events rejected
          WHERE rejected.operation_id = operation_events.operation_id
            AND rejected.payload->>'failure_stage' = 'validation'
      )
"""


# First and last moment of one operation, for the latest-operation lookups below.
def _operation_span(operation_id: str) -> str:
    return f"""
    SELECT min(occurred_at) AS started_at,
           max(occurred_at) FILTER (WHERE status IN ('succeeded', 'failed')) AS finished_at
    FROM {SCHEMA}.operation_events
    WHERE operation_id = {operation_id}
"""


# Activity per catalog environment, derived from the event journal rather than
# labels. The latest operation is not bounded by %(window)s: an environment
# nobody touched for longer than the window still names its last run. Each
# lookup is one LIMIT 1 on an index keyed by environment (arranger migrations
# 0011 and 0013), so the journal is never sorted as a whole; only the counters
# read the window.
ENVIRONMENT_ACTIVITY = f"""
SELECT e.name AS environment,
       l.operation_id, l.status, l.event_type, l.occurred_at, l.execution, l.payload,
       s.started_at, s.finished_at,
       c.operations, c.operations_7d,
       m.operation_id AS mutating_operation_id,
       m.status AS mutating_status,
       m.event_type AS mutating_event_type,
       m.occurred_at AS mutating_occurred_at,
       m.execution AS mutating_execution,
       m.payload AS mutating_payload,
       ms.started_at AS mutating_started_at,
       ms.finished_at AS mutating_finished_at
FROM {SCHEMA}.environments e
JOIN LATERAL (
    SELECT operation_id, status, event_type, occurred_at, execution, payload
    FROM {SCHEMA}.operation_events
    WHERE payload ? 'environment'
      AND payload->>'environment' = e.name
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) l ON TRUE
CROSS JOIN LATERAL ({_operation_span("l.operation_id")}) s
LEFT JOIN LATERAL (
    SELECT operation_id, status, event_type, occurred_at, execution, payload
    FROM {SCHEMA}.operation_events
    -- A test's action is its pytest marker (`smoke`), so it is not a diff and
    -- used to become the lamp. The stand colour is apply or delete only.
    WHERE event_type IN ({_DEPLOYMENT_TYPES})
      AND payload->>'environment' = e.name
      AND payload->>'action' IN ('apply', 'delete')
      -- Rejected parameters never reached the cluster, so they are not the stand.
      AND coalesce(payload->>'failure_stage', '') <> 'validation'
      {_NOT_A_REJECTED_COMMAND}
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) m ON TRUE
LEFT JOIN LATERAL ({_operation_span("m.operation_id")}) ms ON m.operation_id IS NOT NULL
CROSS JOIN LATERAL (
    SELECT count(DISTINCT operation_id) FILTER (
               WHERE occurred_at > now() - %(window)s::interval
           ) AS operations,
           count(DISTINCT operation_id) FILTER (
               WHERE occurred_at > now() - interval '7 days'
           ) AS operations_7d
    FROM {SCHEMA}.operation_events
    WHERE payload ? 'environment'
      AND payload->>'environment' = e.name
      AND occurred_at > now() - greatest(%(window)s::interval, interval '7 days')
) c
WHERE e.is_active
"""

# `environments`, `repo_urls`, and `image_names` are aggregated into the list
# on purpose: an importer that reads the whole catalog would otherwise need one
# detail request per service. `DISTINCT` only deduplicates — the explicit
# `ORDER BY` is what fixes the element order, so two consecutive reads of an
# unchanged catalog are byte-identical.
_SERVICE_AGGREGATES = f"""
       coalesce((SELECT jsonb_agg(DISTINCT m.environment_name ORDER BY m.environment_name)
                 FROM {SCHEMA}.service_environment_map m
                 WHERE m.service_name = s.name AND m.is_active), '[]'::jsonb)
           AS environments,
       coalesce((SELECT jsonb_agg(DISTINCT r.gitlab_url ORDER BY r.gitlab_url)
                 FROM {SCHEMA}.service_repos r
                 WHERE r.service_name = s.name AND r.is_active
                   AND r.gitlab_url IS NOT NULL), '[]'::jsonb)
           AS repo_urls,
       coalesce((
           SELECT jsonb_agg(DISTINCT img ORDER BY img)
           FROM (
               SELECT r.image->>'image_name' AS img
               FROM {SCHEMA}.service_repos r
               WHERE r.service_name = s.name AND r.is_active
               UNION
               SELECT r.migrations_image->>'image_name'
               FROM {SCHEMA}.service_repos r
               WHERE r.service_name = s.name AND r.is_active
               UNION
               SELECT elem->>'image_name'
               FROM {SCHEMA}.service_repos r
               CROSS JOIN LATERAL jsonb_array_elements(
                   CASE
                       WHEN jsonb_typeof(r.aux_images) = 'array' THEN r.aux_images
                       ELSE '[]'::jsonb
                   END
               ) AS elem
               WHERE r.service_name = s.name AND r.is_active
           ) imgs
           WHERE img IS NOT NULL AND btrim(img) <> ''
       ), '[]'::jsonb) AS image_names
"""

SERVICES = f"""
SELECT s.name, s.class_name, s.module, s.service_type, s.pattern, s.description,
       s.aliases, s.deployed_in_tenants, s.source_file, s.first_seen_at, s.last_synced_at,
{_SERVICE_AGGREGATES}
FROM {SCHEMA}.services s
WHERE s.is_active
  AND (
    %(environment)s::text IS NULL OR EXISTS (
      SELECT 1 FROM {SCHEMA}.service_environment_map m
      WHERE m.service_name = s.name AND m.environment_name = %(environment)s AND m.is_active
    )
  )
  AND (
    %(tenant)s::text IS NULL OR EXISTS (
      SELECT 1 FROM {SCHEMA}.service_environment_map m
      WHERE m.service_name = s.name AND m.tenant_name = %(tenant)s AND m.is_active
    )
  )
ORDER BY s.name
"""

SERVICE = f"""
SELECT name, class_name, module, service_type, pattern, description, aliases,
       deployed_in_tenants, dependency_checks, source_file, first_seen_at, last_synced_at
FROM {SCHEMA}.services
WHERE name = %(name)s AND is_active
"""

SERVICE_ENVIRONMENTS = f"""
SELECT m.environment_name, m.tenant_name, m.image_name,
       m.config_file AS service_config_file,
       e.config_file AS environment_config_file
FROM {SCHEMA}.service_environment_map m
LEFT JOIN {SCHEMA}.environments e ON e.name = m.environment_name AND e.is_active
WHERE m.service_name = %(name)s AND m.is_active
ORDER BY m.environment_name
"""

SERVICE_REPOS = f"""
SELECT service_name, repo_name, gitlab_project, gitlab_url, image, migrations_image, aux_images
FROM {SCHEMA}.service_repos
WHERE service_name = %(name)s AND is_active
ORDER BY repo_name
"""

# Catalog repositories that build one of these image names.
IMAGE_SERVICE_OWNERS = f"""
SELECT r.service_name, r.repo_name, r.gitlab_project, r.gitlab_url,
       r.image->>'image_name' AS image_name
FROM {SCHEMA}.service_repos r
WHERE r.is_active
  AND r.image->>'image_name' = ANY(%(images)s)
ORDER BY image_name, r.service_name, r.repo_name
"""

SERVICE_DEPENDENCIES = f"""
SELECT service_a, service_b, relation_type, source, cluster, environment,
       static_target, probe_module
FROM {SCHEMA}.dependencies
WHERE is_active
  AND (service_a = %(name)s OR (relation_type <> 'requires_infra' AND service_b = %(name)s))
ORDER BY service_a, service_b
"""

# Every active edge in one response. The UI asks per service, an importer needs
# the whole graph: 446 edges today, ~100 KB, so one request beats 180.
DEPENDENCIES = f"""
SELECT service_a, service_b, relation_type, source, cluster, environment,
       static_target, probe_module
FROM {SCHEMA}.dependencies
WHERE is_active
  AND (
    %(service)s::text IS NULL
    OR service_a = %(service)s
    OR (relation_type <> 'requires_infra' AND service_b = %(service)s)
  )
ORDER BY service_a, service_b, relation_type, source
"""

TERRAFORM_STACKS = f"""
SELECT id, class_name, module, description, category, provider_kind, depends_on,
       deployed_in_tenants, source_file, tf_invoke, first_seen_at
FROM {SCHEMA}.terraform_stacks
WHERE is_active
  AND (%(tenant)s::text IS NULL OR deployed_in_tenants ? %(tenant)s)
ORDER BY id
"""

# Last terraform operation per tenant+stack of the catalog, not bounded by
# %(window)s, the same way as environments. The nightly drift scan writes a
# heavy payload for every stack, so the journal is never sorted by stack: each
# pair is two LIMIT 1 lookups on arranger's stack indexes (migration 0013), and
# only the winners' payloads are read. The `<> 'diff'` predicate is spelled
# exactly as the partial index's, or Postgres cannot use it.
STACK_ACTIVITY = f"""
WITH pairs AS (
    SELECT DISTINCT t.tenant, s.id AS stack
    FROM {SCHEMA}.terraform_stacks s
    CROSS JOIN LATERAL jsonb_array_elements_text(
        coalesce(s.deployed_in_tenants, '[]'::jsonb)
    ) AS t(tenant)
    WHERE s.is_active
)
SELECT p.tenant, p.stack, l.operation_id, l.status, l.event_type, l.occurred_at,
       l.execution, l.payload, s.started_at, s.finished_at,
       c.operations,
       m.operation_id AS mutating_operation_id,
       m.status AS mutating_status,
       m.event_type AS mutating_event_type,
       m.occurred_at AS mutating_occurred_at,
       m.execution AS mutating_execution,
       m.payload AS mutating_payload,
       ms.started_at AS mutating_started_at,
       ms.finished_at AS mutating_finished_at
FROM pairs p
JOIN LATERAL (
    SELECT operation_id, status, event_type, occurred_at, execution, payload
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_TERRAFORM_TYPES})
      AND payload->>'tenant' = p.tenant
      AND payload->>'stack' = p.stack
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) l ON TRUE
CROSS JOIN LATERAL ({_operation_span("l.operation_id")}) s
LEFT JOIN LATERAL (
    SELECT operation_id, status, event_type, occurred_at, execution, payload
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_TERRAFORM_TYPES})
      AND coalesce(payload->>'action', '') <> 'diff'
      AND payload->>'action' IN ('deploy', 'destroy', 'apply')
      -- A rejected tenant or stack never changed the stack.
      AND coalesce(payload->>'failure_stage', '') <> 'validation'
      {_NOT_A_REJECTED_COMMAND}
      AND payload->>'tenant' = p.tenant
      AND payload->>'stack' = p.stack
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) m ON TRUE
LEFT JOIN LATERAL ({_operation_span("m.operation_id")}) ms ON m.operation_id IS NOT NULL
CROSS JOIN LATERAL (
    SELECT count(DISTINCT operation_id) AS operations
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_TERRAFORM_TYPES})
      AND payload->>'tenant' = p.tenant
      AND payload->>'stack' = p.stack
      AND occurred_at > now() - %(window)s::interval
) c
"""


# A run names a host in two ways. `ansible.run` journals the `--limit` the
# operator typed, so an element of it (split on `,` and `:`) must equal the host
# name or address, and a limit with a pattern character names no host. A group
# name, `all` or an empty limit is a run of the inventory, not of any host.
# `ansible.accept-host` journals the address it connected to and no inventory.
# %(window)s is the only parameter; `e` is the event, `h` the host JSON and `i`
# the inventory row.
def _ansible_host_run(event: str = "e", host: str = "h", inventory: str = "i.name") -> str:
    limit = f"btrim({event}.payload->>'limit')"
    return f"""(
        {event}.event_type IN ({_ANSIBLE_TYPES})
        AND (
            (
                {event}.payload->>'cluster' = {inventory}
                AND {limit} !~ '[][!&*~?@]'
                AND (
                    {host}->>'name' = ANY (regexp_split_to_array({limit}, '\\s*[,:]\\s*'))
                    OR {host}->>'address' = ANY (regexp_split_to_array({limit}, '\\s*[,:]\\s*'))
                )
            )
            OR (
                {event}.payload->>'task' = 'ansible.accept-host'
                AND {event}.payload->>'host' = {host}->>'address'
            )
        )
    )"""


# Per host of each active inventory: the last run that names it, its last apply,
# the last apply that succeeded with what it rolled out, and the runs inside %(window)s.
ANSIBLE_HOSTS = f"""
SELECT i.name AS inventory, h->>'name' AS host,
       l.operation_id, l.status, l.event_type, l.occurred_at,
       l.execution, l.payload, s.started_at, s.finished_at,
       c.operations,
       m.operation_id AS mutating_operation_id,
       m.status AS mutating_status,
       m.event_type AS mutating_event_type,
       m.occurred_at AS mutating_occurred_at,
       m.execution AS mutating_execution,
       m.payload AS mutating_payload,
       ms.started_at AS mutating_started_at,
       ms.finished_at AS mutating_finished_at,
       ok.occurred_at AS success_occurred_at,
       ok.operation_id AS success_operation_id,
       ok.execution AS success_execution,
       ok.payload AS success_payload
FROM {SCHEMA}.ansible_inventories i
CROSS JOIN LATERAL jsonb_array_elements(i.hosts) AS h
LEFT JOIN LATERAL (
    SELECT e.operation_id, e.status, e.event_type, e.occurred_at, e.execution, e.payload
    FROM {SCHEMA}.operation_events e
    WHERE {_ansible_host_run()}
    ORDER BY e.occurred_at DESC, e.inserted_at DESC, e.event_id DESC
    LIMIT 1
) l ON TRUE
LEFT JOIN LATERAL ({_operation_span("l.operation_id")}) s ON l.operation_id IS NOT NULL
LEFT JOIN LATERAL (
    SELECT e.operation_id, e.status, e.event_type, e.occurred_at, e.execution, e.payload
    FROM {SCHEMA}.operation_events e
    WHERE e.payload->>'action' = 'apply'
      AND {_ansible_host_run()}
    ORDER BY e.occurred_at DESC, e.inserted_at DESC, e.event_id DESC
    LIMIT 1
) m ON TRUE
LEFT JOIN LATERAL ({_operation_span("m.operation_id")}) ms ON m.operation_id IS NOT NULL
LEFT JOIN LATERAL (
    SELECT e.occurred_at, e.operation_id, e.execution, e.payload
    FROM {SCHEMA}.operation_events e
    WHERE e.payload->>'action' = 'apply'
      AND e.status = 'succeeded'
      AND {_ansible_host_run()}
    ORDER BY e.occurred_at DESC, e.inserted_at DESC, e.event_id DESC
    LIMIT 1
) ok ON TRUE
CROSS JOIN LATERAL (
    SELECT count(DISTINCT e.operation_id) AS operations
    FROM {SCHEMA}.operation_events e
    WHERE e.occurred_at > now() - %(window)s::interval
      AND {_ansible_host_run()}
) c
WHERE i.is_active
ORDER BY i.name, h->>'name'
"""

# Ansible inventories of the catalog with the last run against each one, not
# bounded by %(window)s, and the last apply, which paints the lamp. A check
# never changed a host. Events name the inventory in payload->>'cluster'.
ANSIBLE_INVENTORIES = f"""
SELECT i.name, i.description, i.dynamic, i.groups, i.hosts,
       i.first_seen_at, i.last_synced_at,
       l.operation_id, l.status, l.event_type, l.occurred_at,
       l.execution, l.payload, s.started_at, s.finished_at,
       c.operations,
       m.operation_id AS mutating_operation_id,
       m.status AS mutating_status,
       m.event_type AS mutating_event_type,
       m.occurred_at AS mutating_occurred_at,
       m.execution AS mutating_execution,
       m.payload AS mutating_payload,
       ms.started_at AS mutating_started_at,
       ms.finished_at AS mutating_finished_at
FROM {SCHEMA}.ansible_inventories i
LEFT JOIN LATERAL (
    SELECT operation_id, status, event_type, occurred_at, execution, payload
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_ANSIBLE_TYPES})
      AND payload->>'cluster' = i.name
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) l ON TRUE
LEFT JOIN LATERAL ({_operation_span("l.operation_id")}) s ON l.operation_id IS NOT NULL
LEFT JOIN LATERAL (
    SELECT operation_id, status, event_type, occurred_at, execution, payload
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_ANSIBLE_TYPES})
      AND payload->>'action' = 'apply'
      AND payload->>'cluster' = i.name
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) m ON TRUE
LEFT JOIN LATERAL ({_operation_span("m.operation_id")}) ms ON m.operation_id IS NOT NULL
CROSS JOIN LATERAL (
    SELECT count(DISTINCT operation_id) AS operations
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_ANSIBLE_TYPES})
      AND payload->>'cluster' = i.name
      AND occurred_at > now() - %(window)s::interval
) c
WHERE i.is_active
ORDER BY i.name
"""

# Environment+service pairs whose latest mutating operation failed.
# Same 90-day window as the environment lamp. Diff, generate, and a command
# rejected before it reached the cluster do not count.
# `all-services` is a token, not a service. `namespace` and `_index` are the
# Namespace manifest and the state index that ride along with an apply.
#
# Only `services` and `manifest_state_records` name a service, so events with
# neither are dropped before the unnest. A name an event repeats yields equal
# rows that `DISTINCT ON` folds, which is why the branches are `UNION ALL`.
# `named` is materialized so the sort behind `DISTINCT ON` carries names, not
# the JSON they came from; otherwise it spills to disk.
RED_SERVICE_PAIRS = f"""
WITH scoped AS (
    SELECT operation_id, status, occurred_at, inserted_at, event_id,
           payload->'services' AS services,
           payload->'manifest_state_records' AS records,
           payload->>'environment' AS environment
    FROM {SCHEMA}.operation_events
    WHERE event_type IN ({_ALL_TYPES})
      AND occurred_at > now() - %(window)s::interval
      AND (payload ? 'services' OR payload ? 'manifest_state_records')
      AND coalesce(payload->>'environment', '') <> ''
      AND coalesce(payload->>'action', '') NOT IN ('diff', 'generate', 'synth', 'validate', 'init')
      AND coalesce(payload->>'failure_stage', '') <> 'validation'
      {_NOT_A_REJECTED_COMMAND}
), named AS MATERIALIZED (
    SELECT environment, operation_id, status, occurred_at, inserted_at, event_id,
           service
    FROM scoped
    CROSS JOIN LATERAL (
        SELECT btrim(value) AS service
        FROM jsonb_array_elements_text(
            CASE WHEN jsonb_typeof(services) = 'array' THEN services ELSE '[]'::jsonb END
        ) AS value
        UNION ALL
        SELECT btrim(part)
        FROM unnest(
            string_to_array(
                CASE
                    WHEN jsonb_typeof(services) = 'string'
                    THEN regexp_replace(services #>> '{{}}', '\\s', '', 'g')
                    ELSE ''
                END,
                ','
            )
        ) AS part
        UNION ALL
        SELECT record->>'service'
        FROM jsonb_array_elements(
            CASE WHEN jsonb_typeof(records) = 'array' THEN records ELSE '[]'::jsonb END
        ) AS record
    ) AS names(service)
    WHERE coalesce(service, '') <> ''
      AND service NOT IN ('all-services', 'namespace', '_index')
), latest AS (
    SELECT DISTINCT ON (environment, service)
           environment, service, operation_id, status, occurred_at
    FROM named
    ORDER BY environment, service, occurred_at DESC, inserted_at DESC, event_id DESC
)
SELECT environment, service, operation_id, occurred_at
FROM latest
WHERE status = 'failed'
ORDER BY occurred_at DESC, environment, service
"""

# Environment+selector pairs whose latest finished test run failed, and the
# test names that run recorded as failed. A run that died before CTRF still
# counts: it comes back with an empty test_name and the selector stands in.
RED_TEST_PAIRS = f"""
WITH scoped AS (
    SELECT operation_id, status, occurred_at, inserted_at, event_id, payload,
           payload->>'environment' AS environment,
           payload->>'selector' AS selector
    FROM {SCHEMA}.operation_events
    WHERE event_type = 'test.finished'
      AND occurred_at > now() - %(window)s::interval
      AND coalesce(payload->>'environment', '') <> ''
      AND coalesce(payload->>'selector', '') <> ''
), latest AS (
    SELECT DISTINCT ON (environment, selector)
           environment, selector, operation_id, status, occurred_at, payload
    FROM scoped
    ORDER BY environment, selector, occurred_at DESC, inserted_at DESC, event_id DESC
), named AS (
    SELECT environment, selector, operation_id, occurred_at,
           NULLIF(payload->>'report_url', '') AS report_url,
           test->>'name' AS test_name
    FROM latest
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(payload->'ctrf'->'results'->'tests') = 'array'
            THEN payload->'ctrf'->'results'->'tests'
            ELSE '[]'::jsonb
        END
    ) AS test
    WHERE status = 'failed'
      AND test->>'status' = 'failed'
      AND coalesce(test->>'name', '') <> ''
), bare AS (
    SELECT environment, selector, operation_id, occurred_at,
           NULLIF(payload->>'report_url', '') AS report_url,
           NULL::text AS test_name
    FROM latest
    WHERE status = 'failed'
      AND NOT EXISTS (
          SELECT 1
          FROM named
          WHERE named.environment = latest.environment
            AND named.selector = latest.selector
      )
)
SELECT environment, selector, test_name, operation_id, occurred_at, report_url
FROM (
    SELECT * FROM named
    UNION ALL
    SELECT * FROM bare
) AS rows
ORDER BY occurred_at DESC, environment, selector, test_name NULLS LAST
"""

# The nightly drift scan (`inv tf.scan-drift`). One operation per tenant+stack,
# and every operation of one run carries the same `correlation_id` — that column
# is the only thing that groups a run, so an event without it cannot belong to
# one. `action` stays `diff` in the payload on purpose, which is why `scan` is
# what tells a scan apart from a hand-run `inv tf.diff`.
#
# The filter is the predicate of arranger's partial
# `operation_events_drift_scan_run_idx` (migration 0012), word for word: the
# planner only uses a partial index when the query repeats its predicate.
_DRIFT_SCAN_FILTER = f"""
    event_type IN ({_TERRAFORM_TYPES})
      AND payload @> '{{"scan": "drift"}}'
      AND correlation_id IS NOT NULL
"""

# A run narrowed by --tenants/--stacks answers for those stacks and for nothing
# else. Events written before the scanner said so came from the nightly sweep,
# which is the whole fleet.
_FLEET_SCOPE = "coalesce(payload->>'scan_scope', 'fleet') = 'fleet'"

_DRIFT_SCAN_EVENTS = f"""
    SELECT operation_id, correlation_id, status, occurred_at, inserted_at, event_id,
           execution, payload,
           coalesce(payload->>'scan_scope', 'fleet') AS scan_scope
    FROM {SCHEMA}.operation_events
    WHERE {_DRIFT_SCAN_FILTER}
"""

# The newest run that covered the fleet. Runs are ranked on narrow columns
# alone; payloads are opened run by run, newest first, only to ask whether the
# run was a sweep, and the first one that was ends the walk. The inner
# `ORDER BY` is what lets the walk stop there instead of asking every run first.
# The run's own span bounds the look, so `(event_type, occurred_at DESC)` finds
# its events in a few rows.
_LATEST_FLEET_RUN = f"""
    run AS (
        SELECT r.correlation_id, r.started_at
        FROM (
            SELECT correlation_id, min(occurred_at) AS started_at,
                   max(occurred_at) AS last_occurred_at
            FROM {SCHEMA}.operation_events
            WHERE {_DRIFT_SCAN_FILTER}
            GROUP BY correlation_id
            ORDER BY last_occurred_at DESC
        ) AS r
        CROSS JOIN LATERAL (
            SELECT 1
            FROM {SCHEMA}.operation_events
            WHERE {_DRIFT_SCAN_FILTER}
              AND correlation_id = r.correlation_id
              AND occurred_at BETWEEN r.started_at AND r.last_occurred_at
              AND {_FLEET_SCOPE}
            LIMIT 1
        ) AS fleet
        ORDER BY r.last_occurred_at DESC
        LIMIT 1
    )
"""

# What the scan recorded about one stack, read off the payload. Selected with
# `DISTINCT ON (operation_id)` so the last event of each operation wins, which
# is how a stack whose `terraform.finished` has not arrived yet stays `running`
# instead of disappearing from the run.
_DRIFT_STACK_COLUMNS = """
               operation_id,
               payload->>'tenant' AS tenant,
               payload->>'stack' AS stack,
               status,
               occurred_at,
               coalesce((payload->>'infra_drift')::boolean, false) AS infra_drift,
               coalesce((payload->>'pending_changes')::boolean, false) AS pending_changes,
               coalesce((payload->>'infra_drift_resources')::int, 0)
                   AS infra_drift_resources,
               coalesce((payload->>'pending_change_resources')::int, 0)
                   AS pending_change_resources,
               nullif(payload->>'duration_seconds', '')::float8 AS duration_seconds,
               payload->>'error_type' AS error_type,
               -- The failing command and the last lines it printed. Scans that
               -- ran before the scanner published it read as null, the same way
               -- they read for every other field added since.
               payload->>'error' AS error,
               coalesce(payload->'drifted_resources', '[]'::jsonb)
                   AS drifted_resources,
               coalesce(payload->'changed_resources', '[]'::jsonb)
                   AS changed_resources,
               -- The scanner's own verdict. Events written before it carried
               -- one are read the way this API used to read them, so a run from
               -- last week still counts.
               coalesce(
                   payload->>'scan_status',
                   CASE
                       WHEN coalesce((payload->>'infra_drift')::boolean, false)
                            OR coalesce((payload->>'pending_changes')::boolean, false)
                       THEN 'drift'
                       ELSE 'clean'
                   END
               ) AS scan_status,
               -- Why the scan held this stack out. Null for every stack it
               -- planned, and the only place the reason is written down.
               payload->>'skip_reason' AS skip_reason,
               -- Read out of the stack's own terraform state, so it is null for
               -- a stack that records no marker and for events written before
               -- arranger started stamping one.
               payload->>'deployed_git_ref' AS deployed_git_ref
"""

# The verdict counts of one run, over its per-stack rows. `stacks_scanned`
# includes the ones still running, so the three verdict counts are allowed to
# add up to less than it. Resources are summed over the stacks that answered:
# a failed scan reports no number, and a running one has not reported yet.
_DRIFT_STACK_COUNTS = """
           count(*) AS stacks_scanned,
           count(*) FILTER (WHERE status = 'failed') AS stacks_error,
           count(*) FILTER (WHERE status = 'running') AS stacks_running,
           count(*) FILTER (
               WHERE status = 'succeeded' AND scan_status = 'clean'
           ) AS stacks_clean,
           count(*) FILTER (
               WHERE status = 'succeeded' AND scan_status NOT IN ('clean', 'skipped')
           ) AS stacks_drift,
           -- Stacks the scan refuses to plan. Their own bucket: counting them
           -- as findings invents drift nobody can act on, and counting them as
           -- clean claims a verdict nobody reached.
           count(*) FILTER (
               WHERE status = 'succeeded' AND scan_status = 'skipped'
           ) AS stacks_skipped,
           count(*) FILTER (WHERE status = 'succeeded' AND infra_drift)
               AS infra_drift_stacks,
           count(*) FILTER (WHERE status = 'succeeded' AND pending_changes)
               AS pending_changes_stacks,
           coalesce(sum(infra_drift_resources) FILTER (WHERE status = 'succeeded'), 0)::int
               AS infra_drift_resources,
           coalesce(sum(pending_change_resources) FILTER (WHERE status = 'succeeded'), 0)::int
               AS pending_change_resources
"""

# The current state of the fleet: the newest sweep, with anything rescanned
# since laid over it.
#
# The run itself is the newest one that covered the fleet. A targeted rerun is
# the newer answer about the handful of stacks it planned and no answer at all
# about the rest, so taking the newest run of any kind would report a one-stack
# rerun as the state of everything and drop the other two hundred stacks.
#
# `events` stays the sweep alone, because that is what the run's own span and
# arranger ref describe. `current` is what a reader should see now: the sweep
# and every scan since it started, which is one time bound because the sweep's
# own events cannot be older than its start.
_LATEST_DRIFT_RUN = f"""
    {_LATEST_FLEET_RUN}, current AS ({_DRIFT_SCAN_EVENTS}
          AND occurred_at >= (SELECT started_at FROM run)
    ), events AS (
        SELECT current.*
        FROM current
        JOIN run ON run.correlation_id = current.correlation_id
    ), stacks AS (
        SELECT DISTINCT ON (payload->>'tenant', payload->>'stack')
{_DRIFT_STACK_COLUMNS}
        FROM current
        ORDER BY payload->>'tenant', payload->>'stack',
                 occurred_at DESC, inserted_at DESC, event_id DESC
    )
"""

# Counts over the stacks of the run, plus the arranger code version the scan ran
# from.
LATEST_DRIFT_RUN = f"""
WITH {_LATEST_DRIFT_RUN}, span AS (
    SELECT min(occurred_at) AS started_at,
           max(occurred_at) FILTER (WHERE status IN ('succeeded', 'failed')) AS finished_at,
           max(execution->>'arranger_git_ref') AS arranger_git_ref,
           max(execution->>'arranger_git_branch') AS arranger_git_branch
    FROM events
), counted AS (
    SELECT
{_DRIFT_STACK_COUNTS}
    FROM stacks
)
SELECT run.correlation_id AS run_id,
       span.started_at, span.finished_at, span.arranger_git_ref, span.arranger_git_branch,
       counted.stacks_scanned, counted.stacks_clean, counted.stacks_drift,
       counted.stacks_error, counted.stacks_running, counted.stacks_skipped,
       counted.infra_drift_stacks, counted.pending_changes_stacks,
       counted.infra_drift_resources, counted.pending_change_resources
FROM run
CROSS JOIN span
CROSS JOIN counted
"""

LATEST_DRIFT_RUN_ID = f"""
WITH {_LATEST_FLEET_RUN}
SELECT correlation_id AS run_id
FROM run
"""

# Around fifty rows a night, so the per-stack list is not paged.
LATEST_DRIFT_RUN_STACKS = f"""
WITH {_LATEST_DRIFT_RUN}
SELECT operation_id, tenant, stack, status, occurred_at,
       infra_drift, pending_changes, infra_drift_resources, pending_change_resources,
       duration_seconds, error_type, error, drifted_resources, changed_resources,
       scan_status, skip_reason, deployed_git_ref
FROM stacks
WHERE %(tenant)s::text IS NULL OR tenant = %(tenant)s
ORDER BY tenant, stack
"""

TERRAFORM_STACK_DEPENDENCIES = f"""
SELECT stack_a, stack_b, relation_type, source
FROM {SCHEMA}.terraform_stack_dependencies
WHERE is_active
ORDER BY stack_a, stack_b, relation_type
"""

TERRAFORM_TIERS = f"""
SELECT name, talos_version, kubernetes_version, opennebula_frontend_vip,
       default_ceph_csi_backend, tenants, first_seen_at, last_synced_at
FROM {SCHEMA}.terraform_tiers
WHERE is_active
ORDER BY name
"""

CEPH_CLUSTERS = f"""
SELECT name, description, region, fsid, monitors, rbd_pools, rbd_pool_template,
       cephfs_filesystems, rgw_endpoint, rgw_browse_url,
       first_seen_at, last_synced_at
FROM {SCHEMA}.ceph_clusters
WHERE is_active
ORDER BY name
"""

# Secret names and their top-level key names, written by arranger after a
# successful deploy of the SOPS secrets stack. There is no value column.
# `secret_name` is the full Secrets Manager name, `<tenant>/<name>`.
DEPLOYED_SECRET_KEYS = f"""
SELECT tenant, secret_name, keys, applied_at
FROM {SCHEMA}.deployed_secret_keys
WHERE deleted_at IS NULL
  AND (%(tenant)s::text IS NULL OR tenant = %(tenant)s)
ORDER BY tenant, secret_name
"""

# Docker/ECR names a service's repos record. A build is journaled under that
# name, which is often not the k8s service name (inventory-admin-api →
# inventory-api). Inactive repos stay out so a retired mapping cannot pull
# old images onto a page.
_SERVICE_CATALOG_IMAGES = f"""
    SELECT img
    FROM {SCHEMA}.service_repos r
    CROSS JOIN LATERAL (
        SELECT r.image->>'image_name' AS img
        UNION
        SELECT r.migrations_image->>'image_name'
        UNION
        SELECT elem->>'image_name'
        FROM jsonb_array_elements(
            CASE
                WHEN jsonb_typeof(r.aux_images) = 'array' THEN r.aux_images
                ELSE '[]'::jsonb
            END
        ) AS elem
    ) AS names(img)
    WHERE r.service_name = %(service)s
      AND r.is_active
      AND img IS NOT NULL
      AND btrim(img) <> ''
"""


# One row per operation: the latest event of the group plus the span of the group.
# `services` may be a comma-separated string or a JSON array depending on the
# producer, and build events carry the Docker image name in `image_name`.
# A CodeBuild all-services apply stores that token in `services`; the k8s
# names that were applied are on `manifest_state_records`.
#
# Grouping stays skinny on purpose. `execution` and `payload` live in TOAST; if
# the CTE selected them (`o.*`, or Arranger's `operation_lifecycle` view),
# Postgres would detoast every event before LIMIT. That is what cancelled
# `status=succeeded` (the bulk of the journal) at statement_timeout. Filters
# still read payload keys in WHERE. The environments join is only for the
# tenant filter: the default feed does not need it.
# A numbered `days` is the Statistics calendar: local midnight, then `days - 1`
# back. `calendar` is false for the stalled-running scan, which stays a rolling
# `now() - interval` so a job in progress is not pulled in from yesterday.
def _occurred_since(column: str) -> str:
    return f"""(
          %(window)s::interval IS NULL
          OR {column} >= CASE
               WHEN %(calendar)s THEN (
                   date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
               ) AT TIME ZONE %(tz)s
               ELSE now() - %(window)s::interval
             END
        )"""


# The line one event shows. A stored line wins. `-c` is a Nix launch that kept
# only that token, so a deployment is rebuilt from its payload, the same way the
# page does. The event type is named literally so the journal indexes still apply.
# Every stored key is read once, in a derived table Postgres cannot flatten
# (`OFFSET 0`), and the layers above see plain columns. A key named twice in a
# statement is detoasted twice, and a LATERAL over `c.execution->>'k'` is not
# safe either: Memoize repeats that expression in its cache key for every row.
# The payload is read only for the events that need the rebuild.
_COMMAND_EVENTS = f"""command_events AS MATERIALIZED (
    SELECT t.event_id
    FROM (
        SELECT p.event_id,
               CASE
                   WHEN coalesce(p.stored, '') NOT IN ('', '-c') THEN p.stored
                   WHEN p.rebuild
                        AND coalesce(p.action, '') <> ''
                        AND coalesce(p.environment, '') <> ''
                       THEN concat_ws(
                           ' ',
                           'inv k8s.arranger-app.do',
                           '--action', p.action,
                           '--environment', p.environment,
                           CASE
                               WHEN jsonb_typeof(p.services) = 'array'
                                    AND EXISTS (
                                        SELECT 1
                                        FROM jsonb_array_elements_text(p.services) AS name
                                        WHERE btrim(name) <> ''
                                    )
                                   THEN '--services'
                           END,
                           CASE
                               WHEN jsonb_typeof(p.services) = 'array'
                                   THEN (
                                       SELECT string_agg(name, ',' ORDER BY ord)
                                       FROM jsonb_array_elements_text(p.services)
                                            WITH ORDINALITY AS listed(name, ord)
                                       WHERE btrim(name) <> ''
                                   )
                           END,
                           CASE
                               WHEN coalesce(p.tag, '') <> '' THEN '--override-image-tag'
                           END,
                           NULLIF(p.tag, '')
                       )
                   ELSE coalesce(p.stored, '')
               END AS line
        FROM (
            SELECT x.event_id, x.stored, x.rebuild,
                   CASE WHEN x.rebuild THEN x.payload->>'action' END AS action,
                   CASE WHEN x.rebuild THEN x.payload->>'environment' END AS environment,
                   CASE WHEN x.rebuild THEN x.payload->'services' END AS services,
                   CASE WHEN x.rebuild THEN x.payload->>'override_image_tag' END AS tag
            FROM (
                SELECT c.event_id, c.payload,
                       c.execution->>'cli_command' AS stored,
                       c.event_type IN ('deployment.started', 'deployment.finished')
                           AS rebuild
                FROM {SCHEMA}.operation_events c
                WHERE %(command)s::text IS NOT NULL
                  AND {_occurred_since("c.occurred_at")}
                  AND c.event_type = ANY (%(event_types)s::text[])
                OFFSET 0
            ) x
            OFFSET 0
        ) p
        OFFSET 0
    ) t
    WHERE strpos(lower(t.line), lower(%(command)s)) > 0
)"""


def _short_initiator_sql(initiator: str) -> str:
    """`normalize.short_initiator`: an ARN gives its last part, an assumed role its role.

    `codebuild-role*` reads as `codebuild`. The ARN prefix is the five colon
    fields Python's `split(":", 5)` drops; a shorter string is not an ARN here.
    """
    resource = f"regexp_replace({initiator}, '^arn:[^:]*:[^:]*:[^:]*:[^:]*:', '')"
    # Parenthesised: Postgres subscripts only a column or a parenthesised value.
    parts = f"(array_remove(string_to_array({resource}, '/'), ''))"
    return f"""CASE
        WHEN {initiator} NOT LIKE 'arn:%%' OR cardinality({parts}) = 0 THEN {initiator}
        WHEN {parts}[1] = 'assumed-role' AND cardinality({parts}) >= 2
            THEN CASE
                WHEN {parts}[2] LIKE 'codebuild-role%%' THEN 'codebuild'
                ELSE {parts}[2]
            END
        ELSE {parts}[cardinality({parts})]
    END"""


def _shown_name_sql(name: str, mode: str) -> str:
    """`normalize.channel_initiator` on an already trimmed name.

    A laptop run in `local` mode gets the `local:` prefix; Slack, `local:`,
    `gitlab-ci` and `codebuild` names are kept; every `gitlab-ci*` OS user is
    `gitlab-ci`. `mode` is NULL for a manual task, which is never `local`.
    """
    bare = f"CASE WHEN lower({name}) LIKE 'local:%%' THEN substr({name}, 7) ELSE {name} END"
    return f"""CASE
        WHEN {name} IS NULL THEN NULL
        WHEN {name} = '' THEN ''
        WHEN lower({bare}) LIKE 'gitlab-ci%%' THEN 'gitlab-ci'
        WHEN lower({name}) LIKE 'slack:%%' OR lower({name}) LIKE 'local:%%'
             OR lower({name}) IN ('gitlab-ci', 'codebuild') THEN {name}
        WHEN {mode} = 'local' THEN 'local:' || {name}
        ELSE {name}
    END"""


# The name a journal row shows in **by**, as one pass over the window (see
# `_COMMAND_EVENTS`): `initiator` and `mode` are each read once. The name is
# then worked out per distinct (initiator, mode) pair, a few dozen, not per
# event: the text functions cost as much as the reads at 300k events. It is
# masked as the API masks it on the way out, because the page sends back the
# spelling it was shown. The join reads NULL as '' so it can hash; no `by` is
# blank, and a blank initiator or mode never changes the name a pair shows. This stays out of `_OPERATION_GROUPS`: that CTE must
# not name `execution`, or the unfiltered journal detoasts every event before
# LIMIT and hits statement_timeout. With no `by` the scan is not planned at all.
_BY_EVENTS = f"""by_scan AS MATERIALIZED (
    SELECT c.event_id,
           c.execution->>'initiator' AS initiator,
           c.execution->>'mode' AS mode,
           c.execution->'origin'->>'name' AS origin_name
    FROM {SCHEMA}.operation_events c
    WHERE %(by)s::text IS NOT NULL
      AND {_occurred_since("c.occurred_at")}
      AND c.event_type = ANY (%(event_types)s::text[])
), by_distinct AS MATERIALIZED (
    SELECT DISTINCT initiator, mode, origin_name FROM by_scan
), by_named AS MATERIALIZED (
    SELECT d.initiator, d.mode, d.origin_name,
           {_short_initiator_sql("d.initiator")} AS who
    FROM by_distinct d
), by_pairs AS MATERIALIZED (
    SELECT n.initiator, n.mode, n.origin_name
    FROM by_named n
    WHERE CASE
        WHEN NULLIF(BTRIM(n.origin_name), '') IS NOT NULL
            THEN {_short_initiator_sql("btrim(n.origin_name)")}
        ELSE {_shown_name_sql("btrim(n.who)", "n.mode")}
    END = %(by)s::text
), by_events AS MATERIALIZED (
    SELECT e.event_id
    FROM by_scan e
    JOIN by_pairs p
      ON coalesce(p.initiator, '') = coalesce(e.initiator, '')
     AND coalesce(p.mode, '') = coalesce(e.mode, '')
     AND coalesce(p.origin_name, '') = coalesce(e.origin_name, '')
)"""

_MATCH_EVENTS = f"{_BY_EVENTS},\n{_COMMAND_EVENTS}"

# `latest` with its matches joined on the event. A join, not a per-row EXISTS:
# a correlated lookup is one random TOAST read per operation (240 us, a minute
# at 150k), and inside an OR or CASE Postgres cannot turn it into a semi-join.
_LATEST_MATCHED = """latest l
    LEFT JOIN by_events b ON b.event_id = l.event_id
    LEFT JOIN command_events k ON k.event_id = l.event_id"""
_BY_MATCH = "(%(by)s::text IS NULL OR b.event_id IS NOT NULL)"
_COMMAND_MATCH = "(%(command)s::text IS NULL OR k.event_id IS NOT NULL)"

# A closed manual task shows its actor (or `unknown`) under the same rules, with
# the history row's mode, which is never `local`.
_BY_HISTORY = f"""CASE
    WHEN %(by)s::text IS NULL THEN TRUE
    ELSE (
        SELECT v.shown
        FROM (
            SELECT {_short_initiator_sql("coalesce(NULLIF(BTRIM(h.actor), ''), 'unknown')")} AS who
        ) s
        CROSS JOIN LATERAL (
            SELECT {_shown_name_sql("btrim(s.who)", "NULL::text")} AS shown
        ) v
    ) = %(by)s::text
END"""

_OPERATION_EVENT_FILTERS = f"""
        {_occurred_since("o.occurred_at")}
          AND o.event_type = ANY (%(event_types)s::text[])
          AND (
            %(scope)s::text IS NULL
            OR (%(scope)s = 'diff') = CASE
              WHEN o.event_type IN ('tool.started', 'tool.finished')
                THEN coalesce(o.payload->>'read_only', 'false') = 'true'
              ELSE coalesce(o.payload->>'action', '') IN ('diff', 'generate', 'check', 'synth', 'validate', 'init')
            END
          )
          AND (
            %(changed)s::text IS NULL
            OR coalesce(o.payload->>'changed', o.payload->>'manifest_changed') = %(changed)s
          )
          AND (%(stack)s::text IS NULL OR o.payload->>'stack' = %(stack)s)
          AND (
            %(inventory)s::text IS NULL
            OR (
              o.event_type IN ({_ANSIBLE_TYPES})
              AND (
                  o.payload->>'cluster' = %(inventory)s
                  OR (
                      o.payload->>'task' = 'ansible.accept-host'
                      AND %(host)s::text IS NOT NULL
                  )
              )
            )
          )
          AND (
            %(host)s::text IS NULL
            OR EXISTS (
              SELECT 1
              FROM {SCHEMA}.ansible_inventories i
              CROSS JOIN LATERAL jsonb_array_elements(i.hosts) AS h
              WHERE i.name = %(inventory)s
                AND i.is_active
                AND h->>'name' = %(host)s
                AND {_ansible_host_run("o", "h", "i.name")}
            )
          )
          AND (
            %(tenant)s::text IS NULL
            OR coalesce(e.tenant, o.payload->>'tenant') = %(tenant)s
          )
          -- A stand filter. Terraform names a tenant, so it is not included
          -- even when a run also writes this environment name.
          AND (
            %(environment)s::text IS NULL
            OR (
              o.event_type NOT IN ({_TERRAFORM_TYPES})
              AND o.payload->>'environment' = %(environment)s
            )
          )
          -- This stand's runs of a service, plus service-wide work that is not
          -- a deploy to another stand (builds, and anything with no environment).
          -- Terraform changes a tenant, so it is not a run of this service.
          AND (
            %(service_on)s::text IS NULL
            OR (
              o.event_type NOT IN ({_TERRAFORM_TYPES})
              AND (
                o.payload->>'environment' = %(service_on)s
                OR o.event_type IN ('build.started', 'build.finished')
                OR NULLIF(btrim(o.payload->>'environment'), '') IS NULL
              )
            )
          )
          -- Everything that names this environment. Terraform names a tenant,
          -- not a stand, so it is not among what reached the stand.
          AND (
            %(touching)s::text IS NULL
            OR (
              o.event_type NOT IN ({_TERRAFORM_TYPES})
              AND o.payload->>'environment' = %(touching)s
            )
          )
          AND (
            %(service)s::text IS NULL
            OR (
              o.event_type NOT IN ({_TERRAFORM_TYPES})
              AND (
                o.payload->>'image_name' = %(service)s
                OR o.payload->>'image_name' IN (
{_SERVICE_CATALOG_IMAGES}
                )
                -- The service asked for is often not the image that was pushed.
                OR o.payload->'result'->>'image_name' = %(service)s
                OR o.payload->'result'->>'image_name' IN (
{_SERVICE_CATALOG_IMAGES}
                )
                OR (
                  jsonb_typeof(o.payload->'services') = 'array'
                  AND o.payload->'services' ? %(service)s
                )
                OR (
                  jsonb_typeof(o.payload->'services') = 'string'
                  AND %(service)s = ANY(
                    string_to_array(regexp_replace(o.payload->>'services', '\\s', '', 'g'), ',')
                  )
                )
                -- CodeBuild all-services applies store that token in `services`.
                -- The k8s names that were actually applied live on the records.
                OR (
                  jsonb_typeof(o.payload->'manifest_state_records') = 'array'
                  AND o.payload->'manifest_state_records' @> jsonb_build_array(
                    jsonb_build_object('service', %(service)s)
                  )
                )
              )
            )
          )
"""

_OPERATION_GROUPS = f"""
    grouped AS (
        SELECT o.operation_id,
               o.event_id,
               o.event_type,
               o.payload->>'issue' AS issue,
               o.status,
               o.occurred_at,
               min(o.occurred_at) OVER (PARTITION BY o.operation_id) AS started_at,
               max(o.occurred_at) FILTER (WHERE o.status IN ('succeeded', 'failed'))
                   OVER (PARTITION BY o.operation_id) AS finished_at,
               max(o.occurred_at) OVER (PARTITION BY o.operation_id) AS last_occurred_at,
               row_number() OVER (
                   PARTITION BY o.operation_id
                   ORDER BY o.occurred_at DESC, o.inserted_at DESC, o.event_id DESC
               ) AS rn
        FROM {SCHEMA}.operation_events o
        LEFT JOIN {SCHEMA}.environments e
          ON e.name = o.payload->>'environment'
         AND %(tenant)s::text IS NOT NULL
        WHERE {_OPERATION_EVENT_FILTERS}
    ), latest AS (
        SELECT operation_id, event_id, event_type, issue, status, occurred_at,
               started_at, finished_at, last_occurred_at
        FROM grouped
        WHERE rn = 1
    )
"""

# A run still "running" long after it started is a job that was killed before it
# could write its finish. The feed shows it as failed, so the filter has to agree
# — otherwise "failed" would quietly exclude the worst runs of all.
# Parenthesised: the callers AND their own filters after it, and AND binds tighter
# than OR, so without the brackets a `status` of NULL would let every other
# filter through.
_OPERATION_STATUS_FILTER = f"""(
    %(status)s::text IS NULL
    OR (
        'succeeded' = ANY (string_to_array(%(status)s, ','))
        AND l.status = 'succeeded'
    )
    OR (
        'failed' = ANY (string_to_array(%(status)s, ','))
        AND (
            l.status = 'failed'
            OR (l.status = 'running' AND l.started_at < now() - %(stalled_after)s::interval)
        )
    )
    OR (
        'running' = ANY (string_to_array(%(status)s, ','))
        AND l.status = 'running'
        AND l.started_at >= now() - %(stalled_after)s::interval
        -- `started_at` is the first event inside the window; a narrow window
        -- would make a long run that spoke lately look freshly started.
        AND NOT EXISTS (
            SELECT 1 FROM {SCHEMA}.operation_events earlier
            WHERE earlier.operation_id = l.operation_id
              AND earlier.occurred_at < now() - %(stalled_after)s::interval
        )
    )
)
"""

OPERATIONS = f"""
WITH {_OPERATION_GROUPS},
{_MATCH_EVENTS},
page AS MATERIALIZED (
    SELECT l.operation_id, l.event_id, l.event_type, l.status, l.occurred_at,
           l.started_at, l.finished_at, l.last_occurred_at
    FROM {_LATEST_MATCHED}
    WHERE {_OPERATION_STATUS_FILTER}
      AND {_COMMAND_MATCH}
      AND {_BY_MATCH}
    ORDER BY l.last_occurred_at DESC
    LIMIT %(limit)s OFFSET %(offset)s
)
SELECT p.operation_id, p.event_type, p.status, p.occurred_at, o.execution, o.payload,
       p.started_at, p.finished_at
FROM page p
JOIN {SCHEMA}.operation_events o ON o.event_id = p.event_id
ORDER BY p.last_occurred_at DESC
"""

# Every match, not just the page: a feed that reports the size of its own page
# as the total tells the reader the journal ends where the page does.
OPERATIONS_TOTAL = f"""
WITH {_OPERATION_GROUPS},
{_MATCH_EVENTS}
SELECT count(*) AS total
FROM {_LATEST_MATCHED}
WHERE {_OPERATION_STATUS_FILTER}
  AND {_COMMAND_MATCH}
  AND {_BY_MATCH}
"""

# Manual work is displayed as Jira tasks. Cut the page by the union of exact
# operation issues and imported task history, then fetch wide operation JSON only
# for those issues. History has no operational dimensions, so dimension filters
# deliberately exclude it rather than pretending it belongs to a stand/service.
_MANUAL_HISTORY_FILTERS = f"""
    h.task_state = 'done'
    AND NULLIF(btrim(h.issue), '') IS NOT NULL
    AND {_occurred_since("h.closed_at")}
    AND (
        %(status)s::text IS NULL
        OR 'succeeded' = ANY (string_to_array(%(status)s, ','))
    )
    AND (%(scope)s::text IS NULL OR %(scope)s = 'mutating')
    AND %(changed)s::text IS NULL
    AND %(environment)s::text IS NULL
    AND %(tenant)s::text IS NULL
    AND %(service)s::text IS NULL
    AND %(service_on)s::text IS NULL
    AND %(stack)s::text IS NULL
    AND %(inventory)s::text IS NULL
    AND %(host)s::text IS NULL
    AND %(touching)s::text IS NULL
    AND %(command)s::text IS NULL
    AND {_BY_HISTORY}
"""

MANUAL_ISSUE_OPERATIONS = f"""
WITH {_OPERATION_GROUPS},
{_MATCH_EVENTS},
matching AS MATERIALIZED (
    SELECT l.operation_id, l.event_id, l.event_type, l.issue, l.status,
           l.occurred_at, l.started_at, l.finished_at, l.last_occurred_at
    FROM {_LATEST_MATCHED}
    WHERE {_OPERATION_STATUS_FILTER}
      AND {_COMMAND_MATCH}
      AND {_BY_MATCH}
      AND NULLIF(btrim(l.issue), '') IS NOT NULL
), history_matching AS MATERIALIZED (
    SELECT h.issue, h.closed_at, h.actor, h.domain, h.source_path,
           h.source_commit, h.date_source
    FROM {SCHEMA}.manual_task_history h
    WHERE {_MANUAL_HISTORY_FILTERS}
), issue_candidates AS (
    SELECT issue, last_occurred_at
    FROM matching
    UNION ALL
    SELECT issue, closed_at AS last_occurred_at
    FROM history_matching
), issue_page AS MATERIALIZED (
    SELECT issue, max(last_occurred_at) AS issue_last_occurred_at
    FROM issue_candidates
    GROUP BY issue
    ORDER BY issue_last_occurred_at DESC, issue
    LIMIT %(limit)s OFFSET %(offset)s
), feed_rows AS (
    SELECT m.operation_id, m.event_type, m.status, m.occurred_at,
           o.execution, o.payload, m.started_at, m.finished_at,
           p.issue, p.issue_last_occurred_at, m.last_occurred_at AS row_last_occurred_at,
           0 AS row_order
    FROM issue_page p
    JOIN matching m ON m.issue = p.issue
    JOIN {SCHEMA}.operation_events o ON o.event_id = m.event_id

    UNION ALL

    SELECT 'historical-task:' || h.issue AS operation_id,
           'manual.task.closed' AS event_type,
           'succeeded' AS status,
           h.closed_at AS occurred_at,
           jsonb_build_object(
               'mode', 'infra-tasks-history',
               'initiator', coalesce(NULLIF(btrim(h.actor), ''), 'unknown')
           ) AS execution,
           jsonb_build_object(
               'issue', h.issue,
               'task_state', 'done',
               'historical_task', true,
               'domain', h.domain,
               'source_path', h.source_path,
               'source_commit', h.source_commit,
               'date_source', h.date_source
           ) AS payload,
           h.closed_at AS started_at,
           h.closed_at AS finished_at,
           p.issue, p.issue_last_occurred_at, h.closed_at AS row_last_occurred_at,
           1 AS row_order
    FROM issue_page p
    JOIN history_matching h ON h.issue = p.issue
)
SELECT operation_id, event_type, status, occurred_at, execution, payload,
       started_at, finished_at
FROM feed_rows
ORDER BY issue_last_occurred_at DESC, issue, row_last_occurred_at DESC,
         row_order, operation_id
"""

MANUAL_ISSUES_TOTAL = f"""
WITH {_OPERATION_GROUPS},
{_MATCH_EVENTS},
issue_keys AS (
    SELECT l.issue
    FROM {_LATEST_MATCHED}
    WHERE {_OPERATION_STATUS_FILTER}
      AND {_COMMAND_MATCH}
      AND {_BY_MATCH}
      AND NULLIF(btrim(l.issue), '') IS NOT NULL

    UNION ALL

    SELECT h.issue
    FROM {SCHEMA}.manual_task_history h
    WHERE {_MANUAL_HISTORY_FILTERS}
)
SELECT count(DISTINCT issue) AS total
FROM issue_keys
"""

OPERATION_EVENTS = f"""
SELECT event_id, operation_id, correlation_id, event_type, status, occurred_at,
       schema_version, execution, payload, inserted_at
FROM {SCHEMA}.operation_events
WHERE operation_id = %(operation_id)s
ORDER BY occurred_at, inserted_at, event_id
"""

# What `ansible.run` / `ansible.accept-host` put into `execution`. Named one by
# one: the same blob carries `aws_access_key_id`.
ANSIBLE_EXECUTION_KEYS = (
    "source",
    "cluster",
    "host_group",
    "inventory",
    "playbook",
    "limit",
    "tags",
    "mode",
    "run_id",
    "run_dir",
    "exit_code",
    "ci_job_url",
    "ci_user",
    "ssh_secret",
    "ssh_key_fingerprint",
    "host",
    "port",
    "reference_host",
    "reference_port",
    "password_source",
)

# Until the task loads the SSH key, `mode` is still the runner's `local` /
# `codebuild`, so a run that stopped earlier gets no `ansible` object.
_ANSIBLE = f"""CASE WHEN task_name LIKE 'ansible.%%' AND execution ? 'ssh_key_fingerprint'
            THEN jsonb_strip_nulls(jsonb_build_object({
                ", ".join(f"'{key}', execution->'{key}'" for key in ANSIBLE_EXECUTION_KEYS)
            }))
       END AS ansible"""

# Operations that name this inv. One inv can emit several (a multi-image build).
# Repeats the predicate of `operation_events_invocation_id_idx` (migration 23).
_INVOCATION_ID_INDEXED = "(o.execution->>'invocation_id') IS NOT NULL"

_INVOCATION_OPERATIONS = f"""(
    SELECT coalesce(jsonb_agg(operation_id ORDER BY operation_id), '[]'::jsonb)
    FROM (
        SELECT DISTINCT o.operation_id
        FROM {SCHEMA}.operation_events o
        WHERE {_INVOCATION_ID_INDEXED}
          AND o.execution->>'invocation_id' = task_invocations.invocation_id
    ) linked
) AS operation_ids"""

# The command the audit row shows: the stored line, or the argv joined when
# that line was not kept. `cli_argv` is named; the access key is not read.
_AUDIT_SHOWN_COMMAND = """coalesce(
    NULLIF(execution->>'cli_command', ''),
    (
        SELECT string_agg(value, ' ' ORDER BY ord)
        FROM jsonb_array_elements_text(
            CASE
                WHEN jsonb_typeof(execution->'cli_argv') = 'array' THEN execution->'cli_argv'
                ELSE '[]'::jsonb
            END
        ) WITH ORDINALITY AS argv(value, ord)
    ),
    ''
)"""

# CLI audit trail. `page` cuts the `limit`/`offset` window on `task_invocations`
# before reading `execution` row fields or looking up linked `operation_ids`.
# Access keys stay in the table: they are not in this SELECT.
TASK_INVOCATIONS = f"""
WITH page AS MATERIALIZED (
    SELECT invocation_id
    FROM {SCHEMA}.task_invocations
    WHERE (%(status)s::text IS NULL OR status = %(status)s)
      AND {_occurred_since("finished_at")}
      AND CASE
            WHEN %(command)s::text IS NULL THEN TRUE
            ELSE strpos(lower({_AUDIT_SHOWN_COMMAND}), lower(%(command)s)) > 0
          END
    ORDER BY finished_at DESC
    LIMIT %(limit)s OFFSET %(offset)s
),
linked AS (
    SELECT page.invocation_id,
           jsonb_agg(DISTINCT o.operation_id ORDER BY o.operation_id) AS operation_ids
    FROM page
    JOIN {SCHEMA}.operation_events o
      ON {_INVOCATION_ID_INDEXED}
     AND o.execution->>'invocation_id' = page.invocation_id
    GROUP BY page.invocation_id
)
SELECT invocation_id, task_name, status, started_at, finished_at, duration_ms,
       error, os_user, aws_profile, aws_caller_arn,
       execution->>'cli_command' AS cli_command,
       execution->>'tool' AS tool,
       execution->>'trace_id' AS trace_id,
       execution->'parent' AS parent,
       execution->'origin' AS origin,
       {_ANSIBLE},
       coalesce(linked.operation_ids, '[]'::jsonb) AS operation_ids
FROM page
JOIN {SCHEMA}.task_invocations USING (invocation_id)
LEFT JOIN linked USING (invocation_id)
ORDER BY finished_at DESC
"""

TASK_INVOCATIONS_TOTAL = f"""
SELECT count(*) AS total
FROM {SCHEMA}.task_invocations
WHERE (%(status)s::text IS NULL OR status = %(status)s)
  AND {_occurred_since("finished_at")}
  AND CASE
        WHEN %(command)s::text IS NULL THEN TRUE
        ELSE strpos(lower({_AUDIT_SHOWN_COMMAND}), lower(%(command)s)) > 0
      END
"""

# One chain of processes (`execution->>'trace_id'`, see Arranger's operation-tracing
# design). Equality on the expression is what Arranger's trace index serves.
TRACE_INVOCATIONS = f"""
SELECT invocation_id, task_name, status, started_at, finished_at, duration_ms,
       error, os_user, aws_profile, aws_caller_arn,
       execution->>'cli_command' AS cli_command,
       execution->>'tool' AS tool,
       execution->>'trace_id' AS trace_id,
       execution->'parent' AS parent,
       execution->'origin' AS origin,
       {_ANSIBLE},
       {_INVOCATION_OPERATIONS}
FROM {SCHEMA}.task_invocations
WHERE execution->>'trace_id' = %(trace_id)s
ORDER BY started_at, invocation_id
"""

TRACE_EVENTS = f"""
SELECT event_id, operation_id, event_type, status, occurred_at,
       execution->>'invocation_id' AS invocation_id,
       execution->'parent' AS parent,
       execution->'origin' AS origin
FROM {SCHEMA}.operation_events
WHERE execution->>'trace_id' = %(trace_id)s
ORDER BY occurred_at, inserted_at, event_id
"""

TASK_INVOCATION = f"""
SELECT invocation_id, task_name, status, started_at, finished_at, duration_ms,
       error, os_user, aws_profile, aws_caller_arn,
       execution->>'cli_command' AS cli_command,
       execution->>'tool' AS tool,
       execution->>'trace_id' AS trace_id,
       execution->'parent' AS parent,
       execution->'origin' AS origin,
       {_ANSIBLE},
       {_INVOCATION_OPERATIONS}
FROM {SCHEMA}.task_invocations
WHERE invocation_id = %(invocation_id)s
"""

# Users. Everyone who ran something, read from the three places a name lives.
# Only `initiator` and `mode` are named inside `execution`: the same blob holds
# the access key. Finished events carry the outcome and are one per run; every
# kind counts, an Ansible run and a manual task included. The names are turned
# into what a row shows by `normalize.user_rows`.
USER_OPERATIONS = f"""
SELECT NULLIF(BTRIM(o.execution->>'initiator'), '') AS initiator,
       o.execution->>'mode' AS mode,
       NULLIF(BTRIM(o.execution->'origin'->>'name'), '') AS origin_name,
       o.execution->'origin'->>'channel' AS origin_channel,
       count(*) AS operations,
       count(*) FILTER (WHERE o.status = 'failed') AS failed,
       min(o.occurred_at) AS first_at,
       max(o.occurred_at) AS last_at
FROM {SCHEMA}.operation_events o
WHERE o.event_type IN ({_sql_list(event_types(EVENT_KINDS, "finished"))})
  AND {_occurred_since("o.occurred_at")}
GROUP BY 1, 2, 3, 4
"""

USER_RUNS = f"""
SELECT aws_caller_arn, os_user,
       count(*) AS runs,
       min(finished_at) AS first_at,
       max(finished_at) AS last_at
FROM {SCHEMA}.task_invocations
WHERE {_occurred_since("finished_at")}
GROUP BY 1, 2
"""

USER_MANUAL = f"""
SELECT NULLIF(BTRIM(h.actor), '') AS actor,
       count(*) AS closed,
       min(h.closed_at) AS first_at,
       max(h.closed_at) AS last_at
FROM {SCHEMA}.manual_task_history h
WHERE h.task_state = 'done'
  AND NULLIF(BTRIM(h.issue), '') IS NOT NULL
  AND {_occurred_since("h.closed_at")}
GROUP BY 1
"""

# Statistics.
#
# Only `*.finished` events are counted: they are the ones that carry the outcome,
# and one finished event is exactly one completed run. `kind` comes from the
# event family (`build` / `deployment` / `terraform` / `test`) and `action` separates an
# apply from a delete, a terraform deploy from a diff.
_FINISHED_EVENTS = f"""
    SELECT o.occurred_at,
           o.status,
           split_part(o.event_type, '.', 1) AS kind,
           o.payload->>'action' AS action,
           o.payload->>'environment' AS environment,
           -- Deployments name an environment, builds and terraform name a tenant.
           coalesce(e.tenant, o.payload->>'tenant') AS tenant,
           -- Production is declared by the tenant's terraform tier, so the layer
           -- an operation touched is read off the catalog, not off the name.
           t.tf_tier,
           -- How far a failure got: the deploy task records the stage it died in
           -- and, once kubectl has spoken, its verdict.
           o.payload->>'failure_stage' AS failure_stage,
           (o.payload->>'kubectl_successful')::boolean AS kubectl_successful,
           nullif(o.payload->>'duration_seconds', '')::numeric AS duration_seconds,
           o.execution->>'initiator' AS initiator,
           o.execution->>'mode' AS mode,
           o.execution->'origin'->>'user_id' AS origin_user_id,
           o.execution->'origin'->>'name' AS origin_name
    FROM {SCHEMA}.operation_events o
    LEFT JOIN {SCHEMA}.environments e ON e.name = o.payload->>'environment'
    LEFT JOIN {SCHEMA}.tenants t ON t.name = coalesce(e.tenant, o.payload->>'tenant')
    WHERE o.event_type IN ({_FINISHED_TYPES})
      AND o.occurred_at >= (
          date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
      ) AT TIME ZONE %(tz)s
"""

ACTIVITY_DAILY = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT (occurred_at AT TIME ZONE %(tz)s)::date AS day, kind, action, status,
       count(*) AS operations
FROM finished
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4
"""

# Every environment of the window. The table shows the busiest few, but the
# ones it leaves out are still counted, in a remainder row.
ACTIVITY_BY_ENVIRONMENT = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT environment, tenant,
       count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       count(*) AS operations
FROM finished
WHERE environment IS NOT NULL
GROUP BY 1, 2
ORDER BY operations DESC, environment
"""

ACTIVITY_BY_TENANT = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT tenant, kind,
       count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       count(*) AS operations
FROM finished
WHERE tenant IS NOT NULL
GROUP BY 1, 2
ORDER BY tenant, kind
"""

# Quality: what the outcome really was, how long it took, and who asked for it.
#
# The grouping stays coarse — the columns are the few payload fields that tell a
# rejected change apart from a task that died on its own — and the naming of
# those combinations happens in Python, where it can be read and tested.
OUTCOME_BREAKDOWN = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT kind, action, status, failure_stage, kubectl_successful, tf_tier,
       count(*) AS operations
FROM finished
GROUP BY 1, 2, 3, 4, 5, 6
ORDER BY 1, 2, 3
"""

# The same naming, one bucket per day: how each layer's work ended over time.
QUALITY_DAILY = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT (occurred_at AT TIME ZONE %(tz)s)::date AS day,
       kind, action, status, failure_stage, kubectl_successful, tf_tier,
       count(*) AS operations
FROM finished
GROUP BY 1, 2, 3, 4, 5, 6, 7
ORDER BY 1
"""

DURATION_PERCENTILES = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT kind, action,
       count(*) AS operations,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_seconds) AS p50_seconds,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY duration_seconds) AS p90_seconds,
       max(duration_seconds) AS max_seconds
FROM finished
WHERE duration_seconds IS NOT NULL
GROUP BY 1, 2
ORDER BY operations DESC
"""

INITIATOR_BREAKDOWN = f"""
WITH finished AS ({_FINISHED_EVENTS})
SELECT NULLIF(BTRIM(initiator), '') AS initiator,
       origin_user_id, origin_name, mode,
       count(*) AS operations,
       count(*) FILTER (WHERE status = 'failed') AS failed
FROM finished
WHERE (kind = 'deployment' AND action IN ('apply', 'delete'))
   OR (kind = 'terraform' AND action = 'deploy')
   OR kind = 'build'
GROUP BY 1, 2, 3, 4
ORDER BY operations DESC
"""

# One point per day: the last snapshot of that day wins, because a merge-heavy
# day writes several syncs and only the final state is interesting.
INVENTORY_DAILY = f"""
SELECT DISTINCT ON (day)
       (synced_at AT TIME ZONE %(tz)s)::date AS day,
       synced_at, arranger_git_sha, arranger_git_ref,
       tenant_count, environment_count, service_count, service_environment_count,
       service_repo_count, dependency_count, terraform_tier_count,
       terraform_stack_count, terraform_stack_dependency_count, ceph_cluster_count,
       grafana_folder_count, grafana_dashboard_count, kubernetes_cluster_count
FROM {SCHEMA}.catalog_syncs
WHERE synced_at >= (
    date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
) AT TIME ZONE %(tz)s
ORDER BY day, synced_at DESC
"""

# The nightly drift scan over time, one point per day it ran.
#
# A run is dated by its first event, so a scan that crosses midnight stays one
# night. Only runs that covered the fleet are plotted, and when a day holds two
# of them the one that started last wins: averaging two sweeps of one night
# would report a state no scan ever saw. A targeted run measures a handful of
# stacks, so charting it as the day's point would read as the fleet shrinking.
# `findings_nightly` is the four integers Arranger stamps after that sweep;
# a night without a row answers those fields as null.
DRIFT_DAILY = f"""
WITH scan AS ({_DRIFT_SCAN_EVENTS}
      AND occurred_at >= (
          date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
      ) AT TIME ZONE %(tz)s
), runs AS (
    SELECT correlation_id,
           (min(occurred_at) AT TIME ZONE %(tz)s)::date AS day,
           min(occurred_at) AS started_at
    FROM scan
    GROUP BY correlation_id
    HAVING bool_or(scan_scope = 'fleet')
), daily AS (
    SELECT DISTINCT ON (day) day, correlation_id
    FROM runs
    ORDER BY day, started_at DESC
), stacks AS (
    SELECT DISTINCT ON (scan.operation_id)
           daily.day,
           daily.correlation_id,
{_DRIFT_STACK_COLUMNS}
    FROM scan
    JOIN daily ON daily.correlation_id = scan.correlation_id
    ORDER BY scan.operation_id, scan.occurred_at DESC, scan.inserted_at DESC,
             scan.event_id DESC
), counted AS (
    SELECT day, correlation_id,
{_DRIFT_STACK_COUNTS}
    FROM stacks
    GROUP BY day, correlation_id
)
SELECT counted.day, counted.correlation_id AS run_id,
       counted.stacks_scanned, counted.stacks_clean, counted.stacks_drift,
       counted.stacks_error, counted.stacks_running, counted.stacks_skipped,
       counted.infra_drift_stacks, counted.pending_changes_stacks,
       counted.infra_drift_resources, counted.pending_change_resources,
       n.findings_terraform,
       n.findings_kubernetes,
       n.findings_tests
FROM counted
LEFT JOIN {SCHEMA}.findings_nightly n ON n.run_id = counted.correlation_id
ORDER BY counted.day
"""

HEALTH = "SELECT 1 AS ok"

MANUAL_SUMMARY = f"""
WITH exact AS MATERIALIZED (
    SELECT status,
           payload->>'is_rollback' AS is_rollback,
           payload->>'issue' AS issue,
           payload->>'task_state' AS task_state
    FROM {SCHEMA}.operation_events
    WHERE event_type = 'manual.finished'
      AND occurred_at >= (
          date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
      ) AT TIME ZONE %(tz)s
), history AS MATERIALIZED (
    SELECT h.issue
    FROM {SCHEMA}.manual_task_history h
    WHERE h.task_state = 'done'
      AND h.closed_at >= (
          date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
      ) AT TIME ZONE %(tz)s
), task_issues AS (
    SELECT issue FROM exact WHERE issue IS NOT NULL
    UNION
    SELECT issue FROM history
), closed_task_issues AS (
    SELECT issue
    FROM exact
    WHERE task_state = 'done'
      AND issue IS NOT NULL
    UNION
    SELECT issue FROM history
), exact_summary AS (
    SELECT count(*) AS operations,
           count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
           count(*) FILTER (WHERE status = 'failed') AS failed,
           count(*) FILTER (WHERE is_rollback = 'true') AS rollbacks
    FROM exact
)
SELECT s.operations, s.succeeded, s.failed, s.rollbacks,
       (SELECT count(*) FROM task_issues) AS tasks,
       (SELECT count(*) FROM closed_task_issues) AS closed_tasks
FROM exact_summary s
"""

MANUAL_BY_DOMAIN = f"""
SELECT coalesce(payload->>'domain', 'unknown') AS domain,
       count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       count(*) FILTER (WHERE payload->>'is_rollback' = 'true') AS rollbacks,
       count(*) AS operations
FROM {SCHEMA}.operation_events
WHERE event_type = 'manual.finished'
  AND occurred_at >= (
      date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
  ) AT TIME ZONE %(tz)s
GROUP BY 1
ORDER BY operations DESC, domain
"""

MANUAL_BY_ENVIRONMENT = f"""
SELECT payload->>'environment' AS environment,
       coalesce(payload->>'tenant', '') AS tenant,
       count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       count(*) AS operations
FROM {SCHEMA}.operation_events
WHERE event_type = 'manual.finished'
  AND coalesce(payload->>'environment', '') <> ''
  AND occurred_at >= (
      date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
  ) AT TIME ZONE %(tz)s
GROUP BY 1, 2
ORDER BY operations DESC, environment
"""

MANUAL_BY_TENANT = f"""
SELECT coalesce(payload->>'tenant', 'unknown') AS tenant,
       count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       count(*) AS operations
FROM {SCHEMA}.operation_events
WHERE event_type = 'manual.finished'
  AND occurred_at >= (
      date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval
  ) AT TIME ZONE %(tz)s
GROUP BY 1
ORDER BY operations DESC, tenant
"""

# Disposable stands. Which environments are stands is configuration
# (`API_STAND_ENVIRONMENTS`), so every query takes the list as %(stands)s;
# `WITH ORDINALITY` keeps the caller's order in the answer. The window clause is
# the one the other statistics use, so the tab agrees with Activity on where a
# day begins.
_STAND_WINDOW_START = """
    (date_trunc('day', now() AT TIME ZONE %(tz)s) - %(window)s::interval) AT TIME ZONE %(tz)s
"""

# Every apply or delete on a stand, started or finished. The latest one is the
# stand's clock, the same clock the vacant badge and `inv stand.up --take-vacant`
# read; a diff or a test does not touch it. The event types are spelled out, not
# `split_part`, so Postgres can reach them through an index instead of reading
# the whole journal on every request.
_STAND_MUTATING = f"""
    SELECT o.payload->>'environment' AS environment,
           o.payload->>'action' AS action,
           o.event_type, o.status, o.occurred_at, o.inserted_at, o.event_id, o.operation_id,
           o.execution->>'initiator' AS initiator,
           o.execution->>'mode' AS mode,
           o.execution->'origin'->>'user_id' AS origin_user_id,
           o.execution->'origin'->>'name' AS origin_name,
           o.payload->>'failure_stage' AS failure_stage,
           (o.payload->>'kubectl_successful')::boolean AS kubectl_successful,
           o.payload->>'reason' AS reason
    FROM {SCHEMA}.operation_events o
    WHERE o.event_type IN ('deployment.started', 'deployment.finished')
      AND o.payload->>'action' IN ('apply', 'delete')
      AND o.payload->>'environment' = ANY(%(stands)s::text[])
"""

# The latest event is one LIMIT 1 per stand. It needs arranger's partial
# `operation_events_deployment_environment_idx` (migration 0011): with it each
# stand reads a few rows, without it every stand is a scan of the journal.
STAND_STATES = f"""
WITH stands AS (
    SELECT name, ordinality AS position
    FROM unnest(%(stands)s::text[]) WITH ORDINALITY AS s(name, ordinality)
), counted AS (
    SELECT environment, count(*) AS operations
    FROM ({_STAND_MUTATING}) m
    WHERE event_type = 'deployment.finished'
      AND occurred_at >= {_STAND_WINDOW_START}
    GROUP BY environment
)
SELECT s.name AS environment,
       coalesce(l.labels, '{{"owned_by": "devops"}}'::jsonb) AS labels,
       la.action AS last_action,
       la.status AS last_status,
       la.occurred_at AS last_occurred_at,
       la.operation_id AS last_operation_id,
       la.initiator AS last_initiator,
       la.mode AS last_mode,
       coalesce(c.operations, 0) AS operations
FROM stands s
LEFT JOIN {SCHEMA}.environment_labels l ON l.environment_name = s.name
LEFT JOIN LATERAL (
    SELECT action, status, occurred_at, operation_id, initiator, mode
    FROM ({_STAND_MUTATING}) m
    WHERE m.environment = s.name
    ORDER BY occurred_at DESC, inserted_at DESC, event_id DESC
    LIMIT 1
) la ON TRUE
LEFT JOIN counted c ON c.environment = s.name
ORDER BY s.position
"""

# A session is one life of a stand: it opens at a successful apply on a stand
# that was torn down (or never used) and closes at the next successful delete.
# Failed runs open and close nothing.
#
# The window's runs are read, plus each stand's last successful run before it:
# that one says whether the stand was already up when the window began, which
# is all the days chart needs from older history. A session it opens therefore
# reports that run as its start, not the apply that really opened it; every
# consumer compares such a start only against the window start.
STAND_SESSIONS = f"""
WITH finished AS (
    SELECT environment, action, occurred_at, inserted_at, event_id, initiator, mode
    FROM ({_STAND_MUTATING}) m
    WHERE event_type = 'deployment.finished' AND status = 'succeeded'
      AND occurred_at >= {_STAND_WINDOW_START}
    UNION ALL
    SELECT before.*
    FROM unnest(%(stands)s::text[]) AS s(name)
    -- Spelled out rather than read through `_STAND_MUTATING`, so that it is the
    -- predicate of arranger's `operation_events_stand_clock_idx` (migration
    -- 0013) and this LIMIT 1 reads one index entry, not the stand's history.
    CROSS JOIN LATERAL (
        SELECT s.name AS environment, o.payload->>'action' AS action,
               o.occurred_at, o.inserted_at, o.event_id,
               o.execution->>'initiator' AS initiator, o.execution->>'mode' AS mode
        FROM {SCHEMA}.operation_events o
        WHERE o.event_type = 'deployment.finished'
          AND o.status = 'succeeded'
          AND o.payload->>'action' IN ('apply', 'delete')
          AND o.payload->>'environment' = s.name
          AND o.occurred_at < {_STAND_WINDOW_START}
        ORDER BY o.occurred_at DESC, o.inserted_at DESC, o.event_id DESC
        LIMIT 1
    ) before
), marked AS (
    SELECT *,
           lag(action) OVER (
               PARTITION BY environment ORDER BY occurred_at, inserted_at, event_id
           ) AS previous_action
    FROM finished
), edges AS (
    SELECT environment, action, occurred_at, initiator, mode
    FROM marked
    WHERE (action = 'apply' AND previous_action IS DISTINCT FROM 'apply')
       OR (action = 'delete' AND previous_action = 'apply')
), paired AS (
    SELECT environment, action, occurred_at, initiator, mode,
           lead(occurred_at) OVER (PARTITION BY environment ORDER BY occurred_at) AS next_at
    FROM edges
)
SELECT environment, occurred_at AS started_at, next_at AS ended_at, initiator, mode
FROM paired
WHERE action = 'apply'
ORDER BY started_at
"""

STAND_DAILY_OPERATIONS = f"""
WITH mutating AS ({_STAND_MUTATING})
SELECT (occurred_at AT TIME ZONE %(tz)s)::date AS day, action, status, count(*) AS operations
FROM mutating
WHERE event_type = 'deployment.finished'
  AND occurred_at >= {_STAND_WINDOW_START}
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3
"""

# `stand.*` tasks name no environment in their own row, and every one of them
# acts on a disposable stand, so the task audit is read whole.
_STAND_TASKS = f"""
    SELECT task_name, status, started_at, duration_ms
    FROM {SCHEMA}.task_invocations
    WHERE task_name LIKE 'stand.%%'
      AND status IN ('succeeded', 'failed')
      AND started_at >= {_STAND_WINDOW_START}
"""

STAND_DAILY_TASKS = f"""
WITH tasks AS ({_STAND_TASKS})
SELECT (started_at AT TIME ZONE %(tz)s)::date AS day, task_name, status, count(*) AS runs
FROM tasks
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3
"""

STAND_TASKS = f"""
WITH tasks AS ({_STAND_TASKS})
SELECT task_name,
       count(*) AS runs,
       count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms)
           FILTER (WHERE status = 'succeeded') AS p50_ms,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY duration_ms)
           FILTER (WHERE status = 'succeeded') AS p90_ms,
       max(duration_ms) FILTER (WHERE status = 'succeeded') AS max_ms
FROM tasks
GROUP BY task_name
ORDER BY runs DESC, task_name
"""

STAND_INITIATORS = f"""
WITH mutating AS ({_STAND_MUTATING})
SELECT initiator, mode, environment, origin_user_id, origin_name,
       count(*) AS operations,
       count(*) FILTER (WHERE status = 'failed') AS failed,
       max(occurred_at) AS last_at
FROM mutating
WHERE event_type = 'deployment.finished'
  AND occurred_at >= {_STAND_WINDOW_START}
GROUP BY 1, 2, 3, 4, 5
"""

STAND_FAILURES = f"""
WITH mutating AS ({_STAND_MUTATING})
SELECT action, failure_stage, kubectl_successful, count(*) AS operations
FROM mutating
WHERE event_type = 'deployment.finished'
  AND status = 'failed'
  AND occurred_at >= {_STAND_WINDOW_START}
GROUP BY 1, 2, 3
ORDER BY operations DESC
"""

# `reason` is written by arranger on the delete that reclaims a stand:
# `reclaim` by `stand.up --take-vacant`, `reap` by `stand.reap`.
STAND_RECLAIMS = f"""
WITH mutating AS ({_STAND_MUTATING})
SELECT reason, count(*) AS operations
FROM mutating
WHERE event_type = 'deployment.finished'
  AND action = 'delete'
  AND reason IS NOT NULL
  AND occurred_at >= {_STAND_WINDOW_START}
GROUP BY reason
ORDER BY reason
"""

# Release analytics.
#
# A release semver is `1.2.3` or `v1.2.3` with no prerelease. The previous
# release of the same image can sit outside the window, so the lag runs over
# the whole history and the window is applied after it. RC tags are not
# releases. A deploy carries a version only when `override_image_tag` is itself
# a release semver; the tag pinned in config is not on the event.
_RELEASE_SEMVER = r"^v?[0-9]+\.[0-9]+\.[0-9]+$"
_RELEASE_SEMVER_PARTS = r"^v?([0-9]+)\.([0-9]+)\.([0-9]+)$"

_RELEASE_VERSION = f"""
COALESCE(
    CASE
        WHEN payload->>'tag' ~ '{_RELEASE_SEMVER}' THEN payload->>'tag'
    END,
    (
        SELECT elem
        FROM jsonb_array_elements_text(
            CASE
                WHEN jsonb_typeof(payload->'additional_tags') = 'array'
                THEN payload->'additional_tags'
                ELSE '[]'::jsonb
            END
        ) AS elem
        WHERE elem ~ '{_RELEASE_SEMVER}'
        ORDER BY elem
        LIMIT 1
    )
)
"""

RELEASE_BUILDS = f"""
WITH versioned AS (
    SELECT occurred_at,
           payload->>'image_name' AS image,
           {_RELEASE_VERSION} AS version
    FROM {SCHEMA}.operation_events
    WHERE event_type = 'build.finished'
      AND status = 'succeeded'
      AND payload->>'image_name' IS NOT NULL
), parsed AS (
    SELECT occurred_at, image, version,
           (regexp_match(version, '{_RELEASE_SEMVER_PARTS}'))[1]::int AS major,
           (regexp_match(version, '{_RELEASE_SEMVER_PARTS}'))[2]::int AS minor,
           (regexp_match(version, '{_RELEASE_SEMVER_PARTS}'))[3]::int AS patch
    FROM versioned
    WHERE version IS NOT NULL
), ordered AS (
    SELECT occurred_at, image, version, major, minor, patch,
           lag(major) OVER (PARTITION BY image ORDER BY occurred_at, version) AS prev_major,
           lag(minor) OVER (PARTITION BY image ORDER BY occurred_at, version) AS prev_minor,
           lag(patch) OVER (PARTITION BY image ORDER BY occurred_at, version) AS prev_patch
    FROM parsed
)
SELECT image, version, major, minor, patch, prev_major, prev_minor, prev_patch,
       occurred_at,
       (occurred_at AT TIME ZONE %(tz)s)::date AS day
FROM ordered
WHERE occurred_at >= {_STAND_WINDOW_START}
ORDER BY occurred_at DESC, image
"""

# The last test.finished for the same environment in the 24 hours before a
# successful apply. No row means the release went out without a suite run.
RELEASE_DEPLOYS = f"""
WITH applies AS (
    SELECT o.occurred_at,
           o.payload->>'environment' AS environment,
           CASE
               WHEN lower(t.tf_tier) IN ('prod', 'production') THEN 'production'
               WHEN lower(t.tf_tier) IN ('stage', 'staging') THEN 'staging'
               ELSE 'other'
           END AS scope,
           coalesce(o.payload->>'override_image_tag', '') ~ '{_RELEASE_SEMVER}' AS versioned
    FROM {SCHEMA}.operation_events o
    LEFT JOIN {SCHEMA}.environments e ON e.name = o.payload->>'environment'
    LEFT JOIN {SCHEMA}.tenants t ON t.name = e.tenant
    WHERE o.event_type = 'deployment.finished'
      AND o.status = 'succeeded'
      AND o.payload->>'action' = 'apply'
      AND o.occurred_at >= {_STAND_WINDOW_START}
)
SELECT (a.occurred_at AT TIME ZONE %(tz)s)::date AS day,
       a.scope,
       count(*) AS applies,
       count(*) FILTER (WHERE a.versioned) AS versioned,
       count(*) FILTER (WHERE gate.status = 'succeeded') AS tested,
       count(*) FILTER (WHERE gate.status = 'failed') AS tested_red,
       count(*) FILTER (WHERE gate.status IS NULL) AS untested
FROM applies a
LEFT JOIN LATERAL (
    SELECT t.status
    FROM {SCHEMA}.operation_events t
    WHERE t.event_type = 'test.finished'
      AND t.payload->>'environment' = a.environment
      AND t.occurred_at <= a.occurred_at
      AND t.occurred_at > a.occurred_at - interval '24 hours'
    ORDER BY t.occurred_at DESC
    LIMIT 1
) gate ON true
GROUP BY 1, 2
ORDER BY 1, 2
"""

RELEASE_TESTS = f"""
SELECT status, count(*) AS runs
FROM {SCHEMA}.operation_events
WHERE event_type = 'test.finished'
  AND occurred_at >= {_STAND_WINDOW_START}
GROUP BY status
"""

RELEASE_SERVICE_COUNT = f"""
SELECT service_count
FROM {SCHEMA}.catalog_syncs
ORDER BY synced_at DESC
LIMIT 1
"""
