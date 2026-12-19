import { isReadOnlyAction } from "./mutatingCounts.js";
import { failingInventories } from "./ansibleInventory.js";
import { isValidationFailure, standFailureOperationId } from "./standLamp.js";

const STALL_AFTER_MS = 60 * 60 * 1000;

function isStalled(op, now) {
  if (!op || op.status !== "running") return false;
  const started = Date.parse(op.started_at || op.occurred_at);
  return Number.isFinite(started) && now - started >= STALL_AFTER_MS;
}

function isReadOnlyRun(op) {
  return isReadOnlyAction(op?.action || op?.payload?.action);
}

/**
 * Tenant+stack pairs the sidebar lamp paints red.
 *
 * Amber while a run is still going. A stalled mutating run counts as failed,
 * the same way the stack lamp does.
 */
export function redStackPairs(stacks, now = Date.now()) {
  const rows = [];
  for (const stack of stacks || []) {
    const byTenant = stack.last_by_tenant || {};
    for (const [tenant, last] of Object.entries(byTenant)) {
      const latest = last.last_operation;
      if (latest?.status === "running" && !isStalled(latest, now)) continue;
      const mutating = last.last_mutating_operation || (isReadOnlyRun(latest) ? null : latest);
      if (!mutating) continue;
      const failed = mutating.status === "failed" || (isStalled(mutating, now) && !isReadOnlyRun(mutating));
      if (!failed) continue;
      rows.push({
        tenant,
        stack: stack.id,
        occurred_at: mutating.occurred_at || null,
        operation_id: mutating.operation_id || null,
      });
    }
  }
  return rows.sort(
    (a, b) =>
      Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0) ||
      a.tenant.localeCompare(b.tenant) ||
      a.stack.localeCompare(b.stack)
  );
}

function namedServices(payload) {
  const names = [];
  const seen = new Set();
  const add = (value) => {
    const name = String(value || "").trim();
    if (!name || name === "all-services" || name === "namespace" || name === "_index" || seen.has(name)) return;
    seen.add(name);
    names.push(name);
  };
  const services = payload?.services;
  if (Array.isArray(services)) {
    for (const name of services) add(name);
  } else if (typeof services === "string") {
    for (const name of services.split(",")) add(name);
  }
  const records = payload?.manifest_state_records;
  if (Array.isArray(records)) {
    for (const row of records) add(row?.service);
  }
  return names;
}

function isMutating(op) {
  const action = op?.payload?.action || "";
  const step = String(op?.event_type || "").split(".")[1] || "";
  return !isReadOnlyAction(action) && !isReadOnlyAction(step);
}

/**
 * Environment+service pairs whose newest mutating operation failed.
 * The mock feed uses this; the API answers the same question in SQL.
 */
export function redServicePairs(operations) {
  const latest = new Map();
  for (const op of operations || []) {
    const environment = op?.payload?.environment;
    if (!environment || !isMutating(op) || isValidationFailure(op)) continue;
    for (const service of namedServices(op.payload)) {
      const key = `${environment}\0${service}`;
      const prev = latest.get(key);
      if (!prev || Date.parse(op.occurred_at) > Date.parse(prev.op.occurred_at)) {
        latest.set(key, { environment, service, op });
      }
    }
  }
  return [...latest.values()]
    .filter((row) => row.op.status === "failed")
    .map((row) => ({
      environment: row.environment,
      service: row.service,
      operation_id: row.op.operation_id,
      occurred_at: row.op.occurred_at,
    }))
    .sort(
      (a, b) =>
        Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0) ||
        a.environment.localeCompare(b.environment) ||
        a.service.localeCompare(b.service)
    );
}

function ctrfFailedNames(payload) {
  const tests = payload?.ctrf?.results?.tests;
  if (!Array.isArray(tests)) return [];
  const names = [];
  const seen = new Set();
  for (const test of tests) {
    if (test?.status !== "failed") continue;
    const name = String(test.name || "").trim();
    if (!name || seen.has(name)) continue;
    seen.add(name);
    names.push(name);
  }
  return names;
}

/**
 * Tests whose newest finished run of that selector failed.
 * Names are the failed cases in that run's CTRF report. A run with no report
 * keeps the selector, so the failure is not dropped.
 */
export function redTestPairs(operations) {
  const latest = new Map();
  for (const op of operations || []) {
    if (op?.event_type !== "test.finished") continue;
    const environment = op.payload?.environment;
    const selector = String(op.payload?.selector || "").trim();
    if (!environment || !selector) continue;
    const key = `${environment}\0${selector}`;
    const prev = latest.get(key);
    if (!prev || Date.parse(op.occurred_at) > Date.parse(prev.occurred_at)) {
      latest.set(key, op);
    }
  }
  const rows = [];
  for (const op of latest.values()) {
    if (op.status !== "failed") continue;
    const base = {
      environment: op.payload.environment,
      selector: String(op.payload.selector).trim(),
      operation_id: op.operation_id || null,
      occurred_at: op.occurred_at || null,
      report_url: op.payload.report_url || null,
    };
    const names = ctrfFailedNames(op.payload);
    if (!names.length) {
      rows.push({ ...base, test_name: null });
      continue;
    }
    for (const test_name of names) rows.push({ ...base, test_name });
  }
  return rows.sort(
    (a, b) =>
      Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0) ||
      a.environment.localeCompare(b.environment) ||
      a.selector.localeCompare(b.selector) ||
      String(a.test_name || "").localeCompare(String(b.test_name || ""))
  );
}

/** Short chip label: the test function, or the selector when the run left no names. */
export function testFailureLabel(row) {
  const name = row?.test_name || row?.selector || "";
  const tail = String(name).split("::").pop();
  return tail || name;
}

/**
 * One row per namespace. The names are the tests still red there.
 */
export function redTestEnvironments(pairs) {
  const byEnvironment = new Map();
  for (const row of pairs || []) {
    if (!row?.environment) continue;
    const label = testFailureLabel(row);
    if (!label) continue;
    const group = byEnvironment.get(row.environment) || {
      environment: row.environment,
      occurred_at: row.occurred_at || null,
      tests: [],
    };
    group.tests.push({
      label,
      test_name: row.test_name || null,
      selector: row.selector || "",
      operation_id: row.operation_id || null,
      occurred_at: row.occurred_at || null,
      report_url: row.report_url || null,
    });
    if (Date.parse(row.occurred_at || 0) > Date.parse(group.occurred_at || 0)) {
      group.occurred_at = row.occurred_at;
    }
    byEnvironment.set(row.environment, group);
  }
  return [...byEnvironment.values()]
    .map((group) => ({
      ...group,
      tests: group.tests.sort(
        (a, b) => a.label.localeCompare(b.label) || a.selector.localeCompare(b.selector)
      ),
    }))
    .sort(
      (a, b) =>
        Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0) ||
        a.environment.localeCompare(b.environment)
    );
}

/** Service names in one namespace whose last apply is still a failure. */
export function stillFailingServices(environment, pairs) {
  const names = [];
  const seen = new Set();
  for (const row of pairs || []) {
    if (row?.environment !== environment || !row?.service || seen.has(row.service)) continue;
    seen.add(row.service);
    names.push(row.service);
  }
  return names;
}

export function serviceStillFailing(environment, service, pairs) {
  return stillFailingServices(environment, pairs).includes(service);
}

/**
 * A red name counts on Findings only while that service is still on the stand.
 * The same cut paints the stand lamp. A known snapshot that no longer lists
 * the name drops it. No snapshot yet keeps the name, so a slow load does not
 * hide a service that is still deployed.
 */
export function redServicesOnStands(pairs, snapshotsByEnv) {
  if (!Array.isArray(pairs)) return pairs;
  return pairs.filter((row) => {
    const snapshot = snapshotsByEnv?.[row?.environment];
    if (!snapshot) return true;
    const deployed = snapshot.services || [];
    return deployed.some((item) => item?.service === row?.service);
  });
}

/**
 * Stands the lamp paints red with no service left in red: the last apply or
 * delete failed (a reap that left only the namespace). The lamp's own verdict
 * is the rule, so Findings and the badge cannot disagree with it. `statusOf`
 * is the lamp (`environmentStandStatus`); `listed` are environments already
 * shown with their red services. A pair list that has not loaded yields none,
 * because every red stand would look serviceless until it arrives.
 */
export function lampOnlyStands(environments, statusOf, pairs, listed = new Set()) {
  if (!Array.isArray(pairs) || !Array.isArray(environments)) return [];
  const rows = [];
  for (const env of environments) {
    if (!env?.name || listed.has(env.name)) continue;
    const stand = statusOf(env);
    if (stand?.status !== "failed" || stand.failing?.length) continue;
    const op = env?.last_mutating_operation || env?.lastOp || env?.last_operation || null;
    rows.push({
      environment: env.name,
      operation_id: standFailureOperationId(env, stand, pairs),
      occurred_at: op?.occurred_at || null,
    });
  }
  return rows.sort(
    (a, b) =>
      Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0) ||
      a.environment.localeCompare(b.environment)
  );
}

/**
 * What the Findings tab badge adds up. Drift stacks and still-failing rows
 * stay separate in the tooltip: they are not the same kind of problem.
 * Kubernetes and tests count namespaces, the same rows the Findings page lists.
 */
export function findingsAttention({
  driftRows = [],
  stacks = [],
  redServices = null,
  redTests = null,
  lampOnly = [],
  ansible = [],
} = {}) {
  const drift = (driftRows || []).length;
  const terraform = redStackPairs(stacks).length;
  const kubernetes =
    (redServices == null ? 0 : redEnvironments(redServices).length) + (lampOnly || []).length;
  const tests = redTests == null ? 0 : redTestEnvironments(redTests).length;
  const ansibleFailing = failingInventories(ansible).length;
  return {
    kubernetes,
    drift,
    terraform,
    ansible: ansibleFailing,
    tests,
    total: kubernetes + drift + terraform + ansibleFailing + tests,
  };
}

function countPhrase(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`;
}

/** Hover text for the Findings badge. Empty when there is nothing to report. */
export function findingsAttentionTitle(counts) {
  const parts = [];
  if (counts.kubernetes) {
    parts.push(`${countPhrase(counts.kubernetes, "namespace", "namespaces")} still failing`);
  }
  if (counts.drift) {
    parts.push(
      `${countPhrase(counts.drift, "stack", "stacks")} the nightly scan did not call clean`
    );
  }
  if (counts.terraform) {
    parts.push(`${countPhrase(counts.terraform, "stack", "stacks")} still failing`);
  }
  if (counts.ansible) {
    parts.push(`${countPhrase(counts.ansible, "inventory", "inventories")} still failing`);
  }
  if (counts.tests) {
    parts.push(`${countPhrase(counts.tests, "test namespace", "test namespaces")} still failing`);
  }
  return parts.join(" · ");
}

/**
 * One row per namespace. The names are the services still red there, so one
 * failed apply of several services (or `all-services`) stays one list.
 */
export function redEnvironments(pairs) {
  const byEnvironment = new Map();
  for (const row of pairs || []) {
    if (!row?.environment || !row?.service) continue;
    const group = byEnvironment.get(row.environment) || {
      environment: row.environment,
      occurred_at: row.occurred_at || null,
      services: [],
    };
    group.services.push({
      service: row.service,
      operation_id: row.operation_id || null,
      occurred_at: row.occurred_at || null,
    });
    if (Date.parse(row.occurred_at || 0) > Date.parse(group.occurred_at || 0)) {
      group.occurred_at = row.occurred_at;
    }
    byEnvironment.set(row.environment, group);
  }
  return [...byEnvironment.values()]
    .map((group) => ({
      ...group,
      services: group.services.sort((a, b) => a.service.localeCompare(b.service)),
    }))
    .sort(
      (a, b) =>
        Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0) ||
        a.environment.localeCompare(b.environment)
    );
}
