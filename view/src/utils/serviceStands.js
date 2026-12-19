/**
 * One row per stand for the service page table. The k8s-state index of a stand
 * is `undefined` while it loads, `null` when it could not be read, and an
 * object once read; those and "this stand does not list the service" are four
 * different answers.
 */
export function serviceStandRows(serviceName, envNames, k8sStateByEnv) {
  return envNames.map((env) => {
    const has = Object.prototype.hasOwnProperty.call(k8sStateByEnv, env);
    const index = has ? k8sStateByEnv[env] : undefined;
    const base = { env, imageTags: [], arrangerRef: null, lastApplyAt: null, ok: null };
    if (!has) return { ...base, state: "loading" };
    if (index === null) return { ...base, state: "unavailable" };
    const row = (index?.services || []).find((item) => item.service === serviceName);
    if (!row) return { ...base, state: "absent" };
    return {
      ...base,
      state: "known",
      imageTags: Array.isArray(row.image_tags) ? row.image_tags : [],
      arrangerRef: row.arranger_git_ref || null,
      lastApplyAt: row.timestamp_utc || null,
      ok: typeof row.action_successful === "boolean" ? row.action_successful : null,
    };
  });
}
