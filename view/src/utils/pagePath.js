/**
 * The line above a page heading. It follows the sidebar: section, then each
 * level under it. The current level is plain text. A level you can open is a
 * link, and that click also focuses its sidebar row. A level that only lives
 * in the sidebar focuses that row.
 */
import { keepPageWindow, parseOpsDays, withDays } from "./opsDays.js";
import { ansibleInventoryPageTo } from "./ansibleInventory.js";
import { stackPageTo, stackTenantPageTo } from "./stackPage.js";

/**
 * The same service with no stand: its card as the whole catalog sees it, with
 * the window the reader chose.
 */
export function allStandsServiceTo(serviceName, days) {
  return withDays({ name: "service", params: { serviceName } }, days);
}

/** The window on this page rides along. Operations keeps `?days=` too. */
function carryDays(to, route) {
  const kept = keepPageWindow(to, route);
  if (kept.query?.days !== undefined) return kept;
  const raw = route?.query?.days;
  const days = Array.isArray(raw) ? raw[0] : raw;
  return days ? withDays(kept, parseOpsDays(days)) : kept;
}

export function sidebarRowId(parts) {
  return ["sidebar", ...parts]
    .map((part) => String(part).replace(/[^\w.-]/g, "_"))
    .join("-");
}

function focus(section, id, extra = {}) {
  return { section, id, ...extra };
}

export function environmentCrumbs({ tenant, envName }) {
  const crumbs = [
    { key: "k8s", label: "k8s", focus: focus("k8s", sidebarRowId(["k8s"])) },
  ];
  if (tenant) {
    crumbs.push({
      key: "tenant",
      label: tenant,
      focus: focus("k8s", sidebarRowId(["k8s", tenant]), { tenant }),
    });
  }
  crumbs.push({ key: "env", label: envName });
  return crumbs;
}

export function serviceCrumbs({ tenant, envName, serviceName, route }) {
  if (!envName) return [{ key: "service", label: serviceName }];
  const crumbs = environmentCrumbs({ tenant, envName });
  const stand = crumbs[crumbs.length - 1];
  stand.to = keepPageWindow({ name: "environment", params: { envName } }, route);
  stand.focus = focus("k8s", sidebarRowId(["env", envName]), { tenant, env: envName });
  crumbs.push({ key: "service", label: serviceName });
  return crumbs;
}

export function stackCrumbs({ tenant, stackId, route, linkStack = false }) {
  const crumbs = [
    { key: "terraform", label: "Terraform", focus: focus("terraform", sidebarRowId(["terraform"])) },
  ];
  if (tenant) {
    crumbs.push({
      key: "tenant",
      label: tenant,
      to: carryDays(stackTenantPageTo(tenant), route),
      focus: focus("terraform", sidebarRowId(["terraform", tenant]), { tenant }),
    });
  }
  const stack = { key: "stack", label: stackId };
  if (linkStack && tenant) {
    stack.to = carryDays(stackPageTo(tenant, stackId), route);
    stack.focus = focus("terraform", sidebarRowId(["terraform", tenant, stackId]), {
      tenant,
      stack: stackId,
    });
  }
  crumbs.push(stack);
  return crumbs;
}

/** Terraform and the tenant. On the tenant's own page the tenant is the current level. */
export function stackTenantCrumbs({ tenant }) {
  return [
    { key: "terraform", label: "Terraform", focus: focus("terraform", sidebarRowId(["terraform"])) },
    { key: "tenant", label: tenant, focus: focus("terraform", sidebarRowId(["terraform", tenant]), { tenant }) },
  ];
}

/** Ansible, the group, and the node. On the group's own page the group is the current level. */
export function ansibleCrumbs({ inventory, host }, route) {
  const group = {
    key: "inventory",
    label: inventory,
    focus: focus("ansible", sidebarRowId(["ansible", inventory]), { inventory }),
  };
  const crumbs = [{ key: "ansible", label: "Ansible", focus: focus("ansible", sidebarRowId(["ansible"])) }, group];
  if (!host) return crumbs;
  group.to = carryDays(ansibleInventoryPageTo(inventory), route);
  crumbs.push({ key: "host", label: host });
  return crumbs;
}
