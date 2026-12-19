import { isStandChange } from "./standLamp.js";

/**
 * While a stand change runs, the stand page re-reads the stand list this often.
 * The list is one small request; the other feeds of the page keep their slow
 * interval. Between two reads a change can start or end up to this late.
 */
export const STAND_CHANGE_REFRESH_MS = 15_000;

/** Matches `STALL_AFTER_MS` in format.js: a run with no finish after an hour is stalled. */
const STALL_AFTER_MS = 60 * 60 * 1000;

/**
 * The stand's running apply or delete, or null. A stalled run is not running:
 * its lamp reads failed, and a highlight on it would never stop.
 */
export function runningStandChange(env, now = Date.now()) {
  const op = env?.last_operation || env?.lastOp || null;
  if (!op || op.status !== "running" || !isStandChange(op)) return null;
  const started = Date.parse(op.started_at || op.occurred_at);
  if (Number.isFinite(started) && now - started >= STALL_AFTER_MS) return null;
  return op;
}

/** The alias that stands for the whole stand; the others are subsets the page cannot name. */
const WHOLE_STAND = "all-services";
const ALIASES = new Set([WHOLE_STAND, "all-ui", "all-core"]);

/** The services the run names itself, aliases left out. */
function namedServices(op) {
  const services = Array.isArray(op?.services) ? op.services : [];
  return services.filter((name) => typeof name === "string" && name && !ALIASES.has(name));
}

/**
 * What a run marks. The services it names, and for `all-services` every service
 * the stand lists (`listed`), less `skipped`. `all-ui` and `all-core` mark
 * nothing: which services they cover is known to Arranger, not to this page.
 */
function marked(op, listed, skipped = []) {
  const names = new Set(namedServices(op));
  if (Array.isArray(op?.services) && op.services.includes(WHOLE_STAND)) {
    for (const name of Array.isArray(listed) ? listed : []) {
      if (!skipped.includes(name)) names.add(name);
    }
  }
  return names;
}

/**
 * Names of the services a running apply on this stand is rolling out. Only an
 * apply marks services: a delete runs on the stand but no service is coming up.
 * `listed` is the services the stand shows, which an `all-services` apply marks
 * as a whole, `namespace` included, since an apply runs it first.
 */
export function deployingServices(env, now = Date.now(), listed = []) {
  const op = runningStandChange(env, now);
  if (!op || op.action !== "apply" || !Array.isArray(op.services)) return new Set();
  return marked(op, listed);
}

/**
 * Services a running apply is rolling out that the stand's list does not show
 * yet, A to Z: new ones, which have no row until the cluster reports them.
 * `present` is the names the list already has. Only services the apply names:
 * an alias is not a service.
 */
export function pendingServices(env, present, now = Date.now()) {
  const listed = present instanceof Set ? present : new Set();
  return [...deployingServices(env, now)].filter((name) => !listed.has(name)).sort(byName);
}

const byName = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/**
 * Names of the services a running delete is removing. Its own mark: a removal
 * is not a failure and not a rollout, so it neither reds nor ambers the row.
 * An `all-services` delete leaves `namespace` alone, as Arranger does.
 */
export function removingServices(env, now = Date.now(), listed = []) {
  const op = runningStandChange(env, now);
  if (!op || op.action !== "delete" || !Array.isArray(op.services)) return new Set();
  return marked(op, listed, ["namespace"]);
}

/**
 * The stand name to re-read on the timer: only the stand on screen, only on the
 * stand page, and only while a change runs there. `null` otherwise.
 */
export function standRefreshEnvName(page, envName, environments, now = Date.now()) {
  if (page !== "environment" || !envName) return null;
  const env = (Array.isArray(environments) ? environments : []).find((row) => row?.name === envName);
  return runningStandChange(env, now) ? envName : null;
}

/** The stand's latest apply or delete, running or finished, or null. */
function lastStandChange(env) {
  for (const op of [env?.last_mutating_operation, env?.last_operation || env?.lastOp]) {
    if (op && isStandChange(op)) return op;
  }
  return null;
}

/**
 * Which stands' service lists are out of date. The list on screen is a snapshot
 * of the cluster read earlier; the stand list, which the page already polls,
 * says when the stand's last apply or delete is a different one. A change that
 * runs is waited for and read once when it ends, and one that started and ended
 * between two polls is not missed: its id is what differs.
 *
 * `known` is what the last call returned (`signatures`), `loaded` the stands
 * whose snapshot is in memory. Only those are ever re-read; the first sight of
 * a stand only sets the baseline.
 */
export function staleSnapshots(known, environments, loaded) {
  const signatures = new Map(known || []);
  const reload = [];
  const names = loaded || new Set();
  for (const env of Array.isArray(environments) ? environments : []) {
    if (!env?.name || !names.has(env.name)) continue;
    const op = lastStandChange(env);
    if (!op) continue;
    const signature = `${op.operation_id}|${op.status}|${op.finished_at || ""}`;
    if (!signatures.has(env.name)) {
      signatures.set(env.name, signature);
    } else if (signatures.get(env.name) !== signature && op.status !== "running") {
      reload.push(env.name);
      signatures.set(env.name, signature);
    }
  }
  return { signatures, reload };
}
