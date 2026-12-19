/** What may paint an environment or stack lamp. A test run is neither. */

/**
 * The command never started: `--services`, tenant, environment, or similar
 * was rejected at the door. The cluster was not touched, so this does not
 * paint a lamp and must not be called apply or generate.
 */
export function isValidationFailure(op) {
  return (op?.payload?.failure_stage || op?.failure_stage) === "validation";
}

export function operationKind(op) {
  return String(op?.event_type || "").split(".")[0];
}

export function operationAction(op) {
  return op?.action || op?.payload?.action || "";
}

/** Kubernetes apply or delete. A test's action is its pytest marker, not this. */
export function isStandChange(op) {
  const action = operationAction(op);
  if (action !== "apply" && action !== "delete") return false;
  const kind = operationKind(op);
  return kind === "" || kind === "deployment";
}

export function isStackChange(op) {
  const action = operationAction(op);
  if (action !== "deploy" && action !== "destroy") return false;
  const kind = operationKind(op);
  return kind === "" || kind === "terraform";
}

export function isLampChange(op) {
  return isStandChange(op) || isStackChange(op);
}

/** Amber while a diff is running, or while an apply/delete/deploy/destroy is. */
export function isRunningLamp(op) {
  return operationAction(op) === "diff" || isLampChange(op);
}

/**
 * The operation a terraform stack's lamp may read. A stack is painted by its
 * deploys and destroys only: a diff or generate is read-only and never amber.
 */
export function stackLampOperation(op) {
  return isStackChange(op) ? op : null;
}

/**
 * Deployed services on this stand whose last apply is still a failure.
 * Before the snapshot is known, every red name for the stand counts.
 */
export function failingDeployedServices(environment, deployedNames, pairs, { snapshotKnown = false } = {}) {
  if (!Array.isArray(pairs)) return [];
  const red = [];
  const seen = new Set();
  for (const row of pairs) {
    if (row?.environment !== environment || !row?.service || seen.has(row.service)) continue;
    seen.add(row.service);
    red.push(row.service);
  }
  if (!snapshotKnown) return red;
  const deployed = new Set(deployedNames || []);
  return red.filter((name) => deployed.has(name));
}

export function failingDeployedTitle(count) {
  if (!count) return "";
  const noun = count === 1 ? "service" : "services";
  return `${count} deployed ${noun} still failing`;
}

const GREEN_TAIL = "and every deployed service's last apply succeeded";

const STAND_STATUS_TITLES = {
  running: "An apply, delete, or diff is running",
  failed: "Last apply or delete failed",
  idle: "No apply or delete in the last 90 days",
};

/** The apply or delete the stand lamp follows. Empty when that operation is absent. */
export function standLampAction(env) {
  const last = env?.lastOp || env?.last_operation;
  const recorded = env?.last_mutating_operation;
  const op = isLampChange(recorded) ? recorded : isLampChange(last) ? last : null;
  const action = operationAction(op);
  return action === "apply" || action === "delete" ? action : "";
}

function greenTitle(action, { snapshotKnown = false, deployedCount = 0 } = {}) {
  if (action === "delete") {
    if (!snapshotKnown) return "Last delete succeeded";
    if (!deployedCount) return "Last delete succeeded and left nothing deployed";
    return `Last delete succeeded, ${GREEN_TAIL}`;
  }
  const verb = action === "apply" ? "apply" : "apply or delete";
  return `Last ${verb} succeeded, ${GREEN_TAIL}`;
}

/** Sidebar hover. A red stand with deployed failures names that count instead. */
export function standStatusTitle(status, failingCount, action, place = {}) {
  const failing = failingDeployedTitle(failingCount);
  if (failing) return failing;
  if (status === "ok") return greenTitle(action, place);
  return STAND_STATUS_TITLES[status] || "";
}

export function standDotTitle(env, stand) {
  return standStatusTitle(stand?.status, stand?.failing?.length || 0, standLampAction(env), {
    snapshotKnown: Boolean(stand?.snapshotKnown),
    deployedCount: stand?.deployedCount || 0,
  });
}

/** Green only when the last apply or delete succeeded and no deployed service is still red. */
export function standLamp(baseLamp, failingCount) {
  if (baseLamp === "running") return baseLamp;
  if (failingCount > 0) return "failed";
  return baseLamp;
}

const STALL_AFTER_MS = 60 * 60 * 1000;

function lampOperation(env) {
  const last = env?.lastOp || env?.last_operation;
  const recorded = env?.last_mutating_operation;
  return isLampChange(recorded) ? recorded : isLampChange(last) ? last : null;
}

/** The apply or delete the stand lamp follows, or null. */
export function standLampOperation(env) {
  return lampOperation(env);
}

/**
 * The namespace is gone: the last apply or delete finished as a successful
 * delete. Whatever the snapshot still lists, kubernetes removes it with the
 * namespace, so the stand has no services to show or to paint red.
 */
export function standTornDown(env) {
  const op = lampOperation(env);
  return Boolean(op) && op.status === "succeeded" && operationAction(op) === "delete";
}

function isStalledLamp(op, now) {
  if (!op || op.status !== "running" || !isLampChange(op)) return false;
  const started = Date.parse(op.started_at || op.occurred_at);
  return Number.isFinite(started) && now - started >= STALL_AFTER_MS;
}

/** Red-service rows for the services still painting this stand. Null when one has no operation id. */
function failingServiceRows(env, stand, pairs) {
  const name = env?.name;
  const rows = [];
  for (const service of stand?.failing || []) {
    const row = (pairs || []).find(
      (item) => item?.environment === name && item?.service === service
    );
    if (!row?.operation_id) return null;
    rows.push(row);
  }
  return rows;
}

/** Latest by the time on the red-service row. A missing time loses to a real one. */
function latestOperationId(rows) {
  let best = null;
  let bestAt = -Infinity;
  for (const row of rows) {
    const at = Date.parse(row?.occurred_at);
    const when = Number.isFinite(at) ? at : -Infinity;
    if (!best || when > bestAt) {
      best = row.operation_id;
      bestAt = when;
    }
  }
  return best;
}

/**
 * The operation a red stand links to.
 *
 * When deployed services are still failing, that is the latest of their
 * operations. When none are, it is the last apply or delete if that run
 * itself failed. A failing service with no operation id leaves no link.
 */
export function standFailureOperationId(env, stand, pairs, now = Date.now()) {
  if (stand?.status !== "failed") return null;
  const failing = stand?.failing || [];
  if (failing.length) {
    const rows = failingServiceRows(env, stand, pairs);
    return rows ? latestOperationId(rows) : null;
  }
  const op = lampOperation(env);
  if (!op?.operation_id) return null;
  if (op.status === "failed" || isStalledLamp(op, now)) return op.operation_id;
  return null;
}

/** True when the services still painting the stand failed in more than one operation. */
export function standFailureSpansSeveralOperations(env, stand, pairs) {
  const rows = failingServiceRows(env, stand, pairs);
  if (!rows?.length) return false;
  return new Set(rows.map((row) => row.operation_id)).size > 1;
}

/** Hover on the failed word. `several` means the link is only the latest failure. */
export function standFailureLinkTitle(baseTitle, several) {
  const opens = several
    ? "Opens the latest of those operations."
    : "Opens that operation.";
  return baseTitle ? `${baseTitle}. ${opens}` : opens;
}
