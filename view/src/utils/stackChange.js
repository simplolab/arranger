import { stackLampOperation } from "./standLamp.js";

/** Matches `STALL_AFTER_MS` in format.js: a run with no finish after an hour is stalled. */
const STALL_AFTER_MS = 60 * 60 * 1000;

/** The runs of one stack in one tenant that make its lamp amber, if any. */
function runningRuns(last, now) {
  return [stackLampOperation(last?.last_operation), last?.last_mutating_operation].filter((op) => {
    if (!op || op.status !== "running") return false;
    const started = Date.parse(op.started_at || op.occurred_at);
    return !(Number.isFinite(started) && now - started >= STALL_AFTER_MS);
  });
}

/**
 * Whether any stack, in any tenant, has a deploy or destroy running. While one
 * does, the stack list is re-read on every poll on every page, so the sidebar
 * lamp turns green when the run ends instead of up to five minutes later.
 */
export function anyStackRunning(stacks, now = Date.now()) {
  return (Array.isArray(stacks) ? stacks : []).some((stack) =>
    Object.values(stack?.last_by_tenant || {}).some((last) => runningRuns(last, now).length > 0)
  );
}

/**
 * The stack page's lamp says a run is going, but the run list, read a moment
 * later, already shows that same run finished. The list is the newer of the two,
 * so the stack list should be read again now rather than a poll later.
 */
export function staleStackLamp(stack, tenant, operations, now = Date.now()) {
  const listed = new Map((Array.isArray(operations) ? operations : []).map((op) => [op?.operation_id, op]));
  return runningRuns(stack?.last_by_tenant?.[tenant], now).some((run) => {
    const seen = listed.get(run.operation_id);
    return Boolean(seen) && seen.status !== "running";
  });
}
