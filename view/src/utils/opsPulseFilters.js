import { operationsKindParam } from "./environmentOpsQuery.js";

/**
 * The slice the Recent operations tiles share with the list under them.
 *
 * Tenant, environment, type, stack and inventory narrow the counts. Status and
 * the mutating/read-only split belong to the tile: folding the page's outcome
 * chips in would zero every tile except the one just opened.
 * An environment wins over a tenant, the same way the feed sends `touching`
 * and leaves `tenant` off.
 */
export function opsApiFilters({ tenant, environment, kind, stack, inventory } = {}) {
  const params = {};
  if (environment) params.touching = environment;
  else if (tenant) params.tenant = tenant;
  const apiKind = operationsKindParam(kind);
  if (apiKind) params.kind = apiKind;
  if (stack) params.stack = stack;
  if (inventory) params.inventory = inventory;
  return params;
}

/** The same slice on a tile link, in the page's own query names. */
export function opsPageFilters({ tenant, environment, kind, stack, inventory } = {}) {
  const query = {};
  if (tenant) query.tenant = tenant;
  if (environment) query.environment = environment;
  if (kind && kind !== "all") query.kind = kind;
  if (stack) query.stack = stack;
  if (inventory) query.inventory = inventory;
  return query;
}

/** Environments the Environments tile counts. Type, stack and inventory do not apply. */
export function pulseEnvironments(environments, { tenant, environment } = {}) {
  return (environments || []).filter((env) => {
    if (environment) return env.name === environment;
    if (tenant) return env.tenant === tenant;
    return true;
  });
}
