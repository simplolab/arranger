import { standFailureOperationId, standLampOperation } from "./standLamp.js";
import { tenantRollup } from "./tenantRollup.js";
import { calendarWindowStart, opsDaysParam, parseOpsDays } from "./opsDays.js";

/**
 * The status on the first line of a page card: the same words a stand shows
 * beside its name, plus when that state dates from. `OK 11h ago`, `FAILED 2h ago`.
 */

const WORD = {
  ok: "OK",
  failed: "FAILED",
  running: "RUNNING",
  idle: "NO OPS",
};

export function cardStatusWord(status) {
  return WORD[status] || WORD.idle;
}

/**
 * One service on one stand, from that stand's snapshot row. A row that does not
 * say whether the apply worked stays idle, so a missing flag is not read as success.
 */
export function serviceOnStandStatus(row) {
  if (!row?.timestamp_utc || typeof row.action_successful !== "boolean") {
    return { status: "idle", iso: "" };
  }
  return {
    status: row.action_successful ? "ok" : "failed",
    iso: row.timestamp_utc,
  };
}

/** The operation that left this service red on this stand, from the red-service pairs. */
export function serviceFailureOperationId(environment, service, pairs) {
  const row = (pairs || []).find((item) => item?.environment === environment && item?.service === service);
  return row?.operation_id || null;
}

/** The lamp of a stack in one tenant, and the time of the deploy or destroy it follows. */
export function stackStatusMoment(lamp, operation) {
  const status = lamp || "idle";
  if (status === "idle" || !operation) return { status: "idle", iso: "" };
  const moment = { status, iso: operation.finished_at || operation.occurred_at || "" };
  if (status === "failed") moment.operationId = operation.operation_id || null;
  return moment;
}

/**
 * A terraform tenant card, rolled up from its stacks as the sidebar row is:
 * FAILED when any stack failed, else RUNNING, else OK. The time and the
 * operation are the newest among the stacks that carry that word.
 * `rows` are `{ lamp, operation }`, one per stack in this tenant.
 */
export function stackTenantStatusMoment(rows) {
  const list = Array.isArray(rows) ? rows : [];
  const { status } = tenantRollup(list.map((row) => row.lamp));
  if (status === "idle") return { status: "idle", iso: "" };
  const moments = list
    .map((row) => stackStatusMoment(row.lamp, row.operation))
    .filter((moment) => moment.status === status && moment.iso)
    .sort((a, b) => Date.parse(b.iso) - Date.parse(a.iso));
  const newest = moments[0];
  if (!newest) return { status, iso: "" };
  return status === "failed" ? { ...newest } : { status, iso: newest.iso };
}

/**
 * A stand card: when its lamp dates from, and the operation behind FAILED.
 * Red services date from their own failing apply; otherwise the apply or delete.
 */
export function standStatusMoment(env, stand, pairs) {
  const status = stand?.status || "idle";
  const op = standLampOperation(env);
  if (status === "failed") {
    const operationId = standFailureOperationId(env, stand, pairs);
    const row = (pairs || []).find((item) => item?.environment === env?.name && item?.operation_id === operationId);
    const iso = stand?.failing?.length
      ? row?.occurred_at || ""
      : op?.status === "running"
        ? op.started_at || op.occurred_at || ""
        : op?.finished_at || op?.occurred_at || "";
    return { status, iso, operationId };
  }
  if (status === "running") {
    const live = env?.last_operation || env?.lastOp || op;
    return { status, iso: live?.started_at || live?.occurred_at || "", operationId: null };
  }
  if (status === "ok") return { status, iso: op?.finished_at || op?.occurred_at || "", operationId: null };
  return { status: "idle", iso: "", operationId: null };
}

/**
 * The smallest window chip whose days reach back to `iso`, never narrower than
 * `current`. A window that already holds the moment stays as the reader set it.
 */
export function windowReaching(iso, current, now = new Date()) {
  const at = Date.parse(iso);
  if (!Number.isFinite(at) || current === "all") return current;
  for (const days of [1, 7, 30, 90]) {
    if (days < current) continue;
    if (at >= calendarWindowStart(days, now)) return days;
  }
  return "all";
}

/**
 * The same card, with `?op=` so its own list opens that operation. The list
 * keeps to its own filters, so the ones that would hide this operation move
 * with the click: the window widens to reach `iso`, the type chips and the
 * status chips return to all, and a non-mutating stack scope returns to the
 * default. Every chip then says what the list shows.
 */
export function cardOperationTo(route, operationId, iso = "") {
  if (!operationId) return null;
  const query = { ...route.query, op: operationId };
  delete query.kind;
  delete query.status;
  if (route.name === "stack" && query.scope === "diff") delete query.scope;
  if (iso) {
    const days = windowReaching(iso, parseOpsDays(route.query?.days));
    if (days === 1) delete query.days;
    else query.days = opsDaysParam(days);
  }
  return {
    name: route.name,
    params: { ...route.params },
    query,
  };
}
