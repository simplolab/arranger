/** One feed row from GET /operations/{id}, so a deep link can sit in the list. */
export function operationSummary(detail) {
  const events = Array.isArray(detail?.events) ? detail.events : [];
  if (!detail?.operation_id || !events.length) return null;
  const ordered = [...events].sort(
    (a, b) => Date.parse(a.occurred_at) - Date.parse(b.occurred_at)
  );
  const latest = ordered[ordered.length - 1];
  const finished = [...ordered]
    .reverse()
    .find((event) => event.status === "succeeded" || event.status === "failed");
  const shown = finished || latest;
  const startMs = Date.parse(ordered[0].occurred_at);
  const endMs = Date.parse(shown.occurred_at);
  return {
    operation_id: detail.operation_id,
    event_type: shown.event_type,
    status: shown.status,
    occurred_at: shown.occurred_at,
    started_at: ordered[0].occurred_at || null,
    finished_at: finished?.occurred_at || null,
    duration_ms:
      Number.isFinite(startMs) && Number.isFinite(endMs) ? Math.max(0, endMs - startMs) : null,
    execution: shown.execution || {},
    payload: shown.payload || {},
    invocation_id: shown.execution?.invocation_id || null,
  };
}

const present = (value) => value !== null && value !== undefined && value !== "";

const RESOURCE_COUNTS = [
  ["resources_added", "added"],
  ["resources_changed", "changed"],
  ["resources_destroyed", "destroyed"],
  ["resources_imported", "imported"],
];

function resourceCount(payload, key) {
  const value = payload[key];
  return Number.isInteger(value) && value >= 0 ? value : null;
}

/**
 * Terraform records `changed`; a Kubernetes apply records `manifest_changed`
 * (the manifest against the last ARRANGER apply, no cluster read). Absent from
 * both is unknown, not a no-op.
 */
function changeFlag(payload) {
  if (typeof payload.changed === "boolean") return payload.changed;
  if (typeof payload.manifest_changed === "boolean") return payload.manifest_changed;
  return null;
}

/**
 * What a finished deploy or apply did to resources. Absent when the run recorded
 * no change flag, so the deploy pill and the Mutating filter stay as they are.
 * Only the counts the payload recorded appear in the title: a Kubernetes apply
 * has no destroyed or imported count.
 */
export function resourceChangeMark(op) {
  const payload = op?.payload;
  if (!payload) return null;
  if (payload.action === "diff" && payload.scan === "drift") {
    if (payload.drift_status === "drift") {
      return { text: "live drift", title: "The cluster differs from the rendered manifest" };
    }
    if (payload.drift_status === "clean") {
      return { text: "in sync", title: "The cluster matches the rendered manifest" };
    }
  }
  if (payload.action === "diff" && Array.isArray(payload.selected_services)) {
    const selected = payload.selected_services;
    const removed = payload.removed_services || [];
    const excluded = payload.excluded_services || [];
    const lines = [
      selected.length && "Pending: " + selected.join(", "),
      excluded.length && "Excluded: " + excluded.join(", "),
      removed.length && "Removed from config: " + removed.join(", "),
    ].filter(Boolean);
    return {
      text: selected.length ? selected.length + " pending" : removed.length ? "review removals" : "no pending deploy",
      title: lines.join("\n") || "No changes since the last recorded apply",
    };
  }
  const changed = changeFlag(payload);
  if (changed === null) return null;
  const counts = RESOURCE_COUNTS.map(([key, label]) => ({
    label,
    value: resourceCount(payload, key),
  })).filter((item) => item.value !== null);
  const title = counts.map((item) => `${item.value} ${item.label}`).join(", ");
  if (changed === false) return { text: "no changes", title: title || "No change recorded" };
  const parts = counts.filter((item) => item.value).map((item) => `${item.value} ${item.label}`);
  if (!parts.length) return { text: "changed", title: title || "Resource counts not recorded" };
  return { text: parts.join(" · "), title };
}

/** `kubectl_apply · ValueError · exit 1` for a failed row; null when nothing is recorded. */
export function failureSummary(op) {
  if (op?.status !== "failed") return null;
  const payload = op.payload || {};
  const exit = present(payload.exit_code) ? payload.exit_code : payload.kubectl_exit_code;
  const parts = [
    payload.failure_stage,
    payload.error_type,
    present(exit) ? `exit ${exit}` : null,
  ].filter(present);
  return parts.length ? parts.join(" · ") : null;
}

/**
 * What the Error block of an open row shows. `record` is the CLI audit row
 * for the row's invocation, `failure` the reason that request failed;
 * a missing record and a missing text stay three different answers.
 */
export function errorBlock({ invocationId, record, failure = null }) {
  if (!invocationId) return { kind: "none" };
  if (record) return present(record.error) ? { kind: "text", text: record.error } : { kind: "none" };
  if (failure) return { kind: "failed", text: failure };
  return { kind: "loading" };
}
