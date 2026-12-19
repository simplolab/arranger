import { rollUpInventoryStatus } from "./ansibleInventory.js";

/**
 * What a tenant row says about its stands (k8s) or stacks (terraform), in the
 * words an Ansible inventory row uses for its nodes: a dot rolled up from the
 * children and `N failing` after the name when any of them failed.
 */
export function tenantRollup(statuses) {
  const list = (statuses || []).filter(Boolean);
  const failing = list.filter((status) => status === "failed").length;
  return {
    status: rollUpInventoryStatus(list, { status: "idle", running: false }),
    failing,
    text: failing ? `${failing} failing` : "",
  };
}

const TITLES = {
  ok: "Every row in this tenant is green",
  failed: "Something in this tenant failed",
  running: "Something in this tenant is running",
  idle: "Not every row in this tenant has a recorded change",
};

export function tenantRollupTitle(status) {
  return TITLES[status] || "";
}
