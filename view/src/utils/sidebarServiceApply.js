/**
 * Last-apply label for a service row in the left sidebar (stand expanded).
 *
 * The k8s-state index keeps one row per service, written on every apply. A failed
 * apply overwrites the row, so the time shown is the last attempt, not the last
 * successful apply. A failed attempt is labelled "failed" so it is not read as success.
 *
 * `relative(iso)` and `absolute(iso)` are passed in (see `relativeTime` and
 * `formatTime` in `@/utils/format`) so this module stays free of the `@/` alias.
 */
export function serviceApplyLabel(row, relative, absolute) {
  const iso = row?.timestamp_utc;
  if (!iso) return { text: "", title: "", failed: false };
  const failed = row.action_successful === false;
  const ago = relative(iso);
  return {
    text: failed ? `failed ${ago}` : ago,
    title: failed
      ? `Last apply failed at ${absolute(iso)}`
      : `Last apply ${absolute(iso)}`,
    failed,
  };
}

/**
 * Last deploy or destroy for one stack in one tenant.
 *
 * `last_mutating_operation` is already on the stack list (`last_by_tenant`),
 * so the sidebar does not ask the journal again. A diff or a drift scan is
 * not this operation. A failed or still-running one is labelled, so the time
 * is not read as a finished success. `lamp` is the stack dot: a run it already
 * calls probably aborted reads failed, the same as the dot.
 */
export function stackApplyLabel(operation, relative, absolute, lamp) {
  const iso = operation?.finished_at || operation?.occurred_at;
  if (!iso) return { text: "", title: "", failed: false };
  const verb = operation.action === "destroy" ? "destroy" : "deploy";
  const failed = operation.status === "failed";
  const running = operation.status === "running";
  const ago = relative(iso);
  if (running && lamp === "failed") {
    return {
      text: `failed ${ago}`,
      title: `Last ${verb} probably aborted, started ${absolute(iso)}`,
      failed: true,
    };
  }
  if (running) {
    return {
      text: `running ${ago}`,
      title: `Last ${verb} running since ${absolute(iso)}`,
      failed: false,
    };
  }
  return {
    text: failed ? `failed ${ago}` : ago,
    title: failed
      ? `Last ${verb} failed at ${absolute(iso)}`
      : `Last ${verb} ${absolute(iso)}`,
    failed,
  };
}
