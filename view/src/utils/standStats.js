import { withDays } from "./opsDays.js";

/**
 * Pure shapes for the Statistics → Stands tab, over `GET /api/v1/stats/stands`.
 *
 * The API decides what a stand's state is; this file only turns the report
 * into chart points and labels, so a reader of the tab and a reader of the
 * JSON agree on every number.
 */

export const STAND_STATE_STYLE = {
  active: { label: "active", badge: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  expired: { label: "expired", badge: "bg-rose-50 text-rose-700 ring-rose-200" },
  free: { label: "free", badge: "bg-slate-100 text-slate-600 ring-slate-200" },
  claimed: { label: "claimed", badge: "bg-amber-50 text-amber-700 ring-amber-200" },
  never: { label: "never used", badge: "bg-white text-slate-400 ring-slate-200" },
};

/** Stacking order, bottom first: what worked, then what did not. */
export const STAND_OPERATION_SERIES = [
  { key: "apply.succeeded", label: "apply", color: "bg-blue-500" },
  { key: "delete.succeeded", label: "delete", color: "bg-slate-400" },
  { key: "apply.failed", label: "apply failed", color: "bg-rose-400" },
  { key: "delete.failed", label: "delete failed", color: "bg-rose-600" },
];

export const STAND_UP_SERIES = [{ key: "up", label: "stands up", color: "bg-emerald-500" }];

function dayLabel(day) {
  return String(day).slice(5);
}

/** `[{ label, values: { "apply.succeeded": n, ... } }]` for StackedBarChart. */
export function standOperationPoints(report) {
  return (report?.days || []).map((entry) => {
    const values = {};
    for (const [action, counts] of Object.entries(entry.operations || {})) {
      for (const [status, count] of Object.entries(counts)) {
        values[`${action}.${status}`] = count;
      }
    }
    return { label: dayLabel(entry.day), values };
  });
}

/** `[{ label, values: { up: n } }]` — stands up at the end of each day. */
export function standUpPoints(report) {
  return (report?.days || []).map((entry) => ({
    label: dayLabel(entry.day),
    values: { up: entry.up || 0 },
  }));
}

/** Route to the stand's last apply or delete in the operations feed; null when there is none. */
export function standLastOperationTo(stand, days) {
  const operationId = stand?.last?.operation_id;
  if (!operationId) return null;
  const to = { name: "operations", query: { environment: stand.environment, op: operationId } };
  return days === undefined ? to : withDays(to, days);
}

/** `10d / 3d` for a stand up ten days against a three-day ttl; `—` for a stand never used. */
export function idleLabel(stand) {
  if (stand?.idle_days === null || stand?.idle_days === undefined) return "—";
  return `${stand.idle_days}d / ${stand.ttl_days}d`;
}

/** Hours from the API as a sentence-length duration: `45m`, `5h`, `2d 3h`. */
export function hoursLabel(hours) {
  if (hours === null || hours === undefined || !Number.isFinite(Number(hours))) return "—";
  const total = Number(hours);
  if (total < 1) return `${Math.max(1, Math.round(total * 60))}m`;
  if (total < 48) return `${Math.round(total)}h`;
  const days = Math.floor(total / 24);
  const rest = Math.round(total - days * 24);
  return rest ? `${days}d ${rest}h` : `${days}d`;
}

/** Session buckets with a width share, so the widest bar is the fullest bucket. */
export function sessionBucketBars(sessions) {
  const buckets = sessions?.buckets || [];
  const max = Math.max(1, ...buckets.map((bucket) => bucket.sessions || 0));
  return buckets.map((bucket) => ({
    bucket: bucket.bucket,
    sessions: bucket.sessions || 0,
    share: ((bucket.sessions || 0) / max) * 100,
  }));
}

/** The reclaim counts as rows, known reasons first with their meaning spelled out. */
export function reclaimRows(reclaims) {
  const meaning = {
    reclaim: "taken by stand.up --take-vacant",
    reap: "torn down by stand.reap",
  };
  return Object.entries(reclaims || {})
    .sort(([a], [b]) => (meaning[b] ? 1 : 0) - (meaning[a] ? 1 : 0) || a.localeCompare(b))
    .map(([reason, operations]) => ({
      reason,
      meaning: meaning[reason] || "reason the CLI stamped on the delete",
      operations,
    }));
}
