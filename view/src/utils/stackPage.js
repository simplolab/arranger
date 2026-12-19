import { DEFAULT_OPS_DAYS, opsDaysParam } from "./opsDays.js";

/** One stack as deployed in one tenant. The same id in another tenant is another page. */
export function stackPageTo(tenant, stackId) {
  return {
    name: "stack",
    params: { tenant, stackId },
  };
}

/** One tenant's terraform: the page that lists its stacks. */
export function stackTenantPageTo(tenant) {
  return {
    name: "tenant-stacks",
    params: { tenant },
  };
}

/**
 * Scope of the stack page's operations column.
 * Missing means mutating: deploy and destroy, the cut a stack click used to open.
 */
export function parseStackPageScope(value) {
  const raw = Array.isArray(value) ? value[0] || "" : typeof value === "string" ? value : "";
  if (raw === "all" || raw === "diff" || raw === "mutating") return raw;
  return "mutating";
}

/** Query value for a scope chip. Mutating stays off the address. */
export function stackPageScopeQuery(scope) {
  if (scope === "all") return "all";
  if (scope === "diff") return "diff";
  return undefined;
}

/** Deploys and destroys of every stack in one tenant. Kind is always terraform. */
export function stackTenantOperationsSearch({ tenant, days = DEFAULT_OPS_DAYS, status, tz = "UTC" } = {}) {
  const params = new URLSearchParams({
    tenant: tenant || "",
    kind: "terraform",
    scope: "mutating",
    limit: "1000",
    days: opsDaysParam(days),
    tz,
  });
  if (status && status !== "all") params.set("status", status);
  return params.toString();
}

/** Operations request for this stack in this tenant. Kind is always terraform. */
export function stackOperationsSearch({
  tenant,
  stack,
  days = DEFAULT_OPS_DAYS,
  scope = "mutating",
  status,
  tz = "UTC",
} = {}) {
  const params = new URLSearchParams({
    tenant: tenant || "",
    stack: stack || "",
    kind: "terraform",
    limit: "1000",
    days: opsDaysParam(days),
    tz,
  });
  if (scope === "diff" || scope === "mutating") params.set("scope", scope);
  if (status && status !== "all") params.set("status", status);
  return params.toString();
}
