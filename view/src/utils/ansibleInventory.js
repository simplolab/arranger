/**
 * Ansible inventories in the left sidebar.
 *
 * A host has its own lamp, from the runs whose limit names that host; a check never
 * paints it green or red. The inventory lamp is rolled up from its hosts: amber while
 * any host (or a run of the whole inventory) is running, red when any host failed,
 * green only when every host is green, grey otherwise. A run still marked running
 * after an hour is probably aborted, the same rule as a build, a service, or a
 * stack: an apply counts as red, a check stops counting as amber. A dynamic
 * inventory (NetBox) lists no hosts and keeps the lamp of its own runs.
 *
 * `relative(iso)` and `absolute(iso)` are passed in so this module stays free of
 * the `@/` alias.
 */

import { ARRANGER_GITLAB_REPO, DEVOPS_ANSIBLE_GITLAB_REPO, gitlabTreeHref } from "./gitlabRef.js";

const LAMP_TITLE = {
  ok: "Every node's last converge succeeded",
  failed: "A node's last converge failed",
  running: "A converge or check is in progress",
  idle: "Not every node has a successful converge",
};

const byName = new Intl.Collator(undefined, { numeric: true });

/** Same hour as a build, a service, or a stack. Past it a running job is probably aborted. */
const STALL_AFTER_MS = 60 * 60 * 1000;

function opAction(op) {
  return op?.action || op?.payload?.action || "";
}

function isStalled(op, now) {
  if (!op || op.status !== "running") return false;
  const started = Date.parse(op.started_at || op.occurred_at);
  return Number.isFinite(started) && now - started >= STALL_AFTER_MS;
}

const HOST_LAMP_TITLE = {
  ok: "Last converge of this node succeeded",
  failed: "Last converge of this node failed",
  running: "A converge or check of this node is in progress",
  idle: "No converge of this node recorded",
};

/** One host page: this host of this inventory. */
export function ansibleHostPageTo(inventory, host) {
  return { name: "ansible-host", params: { inventory, host } };
}

/** One group page: the inventory, its nodes, and the runs against it. */
export function ansibleInventoryPageTo(inventory) {
  return { name: "ansible-inventory", params: { inventory } };
}

/** The group as the sidebar paints it, or null when the catalog has no such inventory. */
export function findAnsibleInventory(inventories, inventoryName) {
  const inventory = (inventories || []).find((row) => row.name === inventoryName);
  return inventory ? paintAnsibleInventory(inventory) : null;
}

/** Every Ansible run against the inventory. A run limited to one node carries the inventory too. */
export function ansibleInventoryOperationsSearch({ inventory, days = 1, status, tz = "UTC" }) {
  const params = new URLSearchParams({
    kind: "ansible",
    inventory,
    limit: "1000",
    days: String(days),
    tz,
  });
  if (status && status !== "all") params.set("status", status);
  return params.toString();
}

export function findAnsibleHost(inventories, inventoryName, hostName) {
  const inventory = (inventories || []).find((row) => row.name === inventoryName);
  if (!inventory) return null;
  const painted = paintAnsibleInventory(inventory);
  const host = painted.hosts?.find((row) => row.name === hostName);
  return host ? { inventory: painted, host } : null;
}

/** Runs that name this host. `host` is what the API resolves against the catalog. */
export function ansibleHostOperationsSearch({ inventory, host, days = 1, status, tz = "UTC" }) {
  const params = new URLSearchParams({
    kind: "ansible",
    inventory,
    host,
    limit: "1000",
    days: String(days),
    tz,
  });
  if (status && status !== "all") params.set("status", status);
  return params.toString();
}

export function hostLampTitle(status) {
  return HOST_LAMP_TITLE[status] || "";
}

/** When the node last converged successfully. Empty when it never did. */
export function hostSuccessLabel(host, relative, absolute) {
  const iso = host?.last_success_at;
  if (!iso) return { text: "", title: "No successful converge recorded" };
  return { text: relative(iso), title: `Last successful converge ${absolute(iso)}` };
}

const NOT_RECORDED = "Not recorded";

function shortSha(sha) {
  return sha.length > 7 ? sha.slice(0, 7) : sha;
}

function gitLine(ref, sha) {
  if (!sha) return ref || NOT_RECORDED;
  return ref && ref !== sha ? `${ref} @ ${shortSha(sha)}` : shortSha(sha);
}

/**
 * What the node's last successful converge rolled out: the Arranger checkout that
 * ran it, the ansible packages, and where the roles came from. Runs before Arranger
 * recorded a field read `Not recorded`.
 */
export function hostRolloutRows(host) {
  const run = host?.last_success;
  if (!run) return [];
  const arrangerSha = run.arranger_git_ref;
  const arrangerHref = gitlabTreeHref(ARRANGER_GITLAB_REPO, arrangerSha);
  const branch = run.arranger_git_branch;
  const arranger = {
    id: "arranger",
    label: "Arranger",
    value: arrangerSha ? shortSha(arrangerSha) : branch || NOT_RECORDED,
    note: arrangerSha && branch && branch !== arrangerSha ? branch : "",
    title: arrangerSha ? `GitLab at ${arrangerSha}` : "",
    href: arrangerHref,
    chip: Boolean(arrangerSha),
  };
  const ansible = {
    id: "ansible",
    label: "Ansible",
    value: [run.ansible_version, run.ansible_core_version && `core ${run.ansible_core_version}`]
      .filter(Boolean)
      .join(" · ") || NOT_RECORDED,
    title: "",
    href: "",
  };
  let roles = { id: "roles", label: "Roles", value: NOT_RECORDED, title: "", href: "" };
  if (run.source === "arranger") {
    roles = { ...roles, value: "Arranger checkout", title: "ansible/ of the Arranger line", href: arrangerHref };
  } else if (run.source === "devops" && run.devops_git_sha) {
    roles = {
      ...roles,
      value: gitLine(run.devops_git_ref, run.devops_git_sha),
      title: `Ansible ${run.devops_git_sha}`,
      href: gitlabTreeHref(DEVOPS_ANSIBLE_GITLAB_REPO, run.devops_git_sha),
    };
  } else if (run.source === "devops") {
    roles = { ...roles, value: "Edited workdir", title: "A re-run in --workdir has no single commit" };
  }
  return [arranger, ansible, roles];
}

function finishedAt(op) {
  return op?.finished_at || op?.occurred_at || null;
}

/**
 * The right side of a node row, the same shape as a service row: a failed converge
 * reads `failed 2h ago`, one in progress `running 5m ago`, otherwise the last
 * successful converge. A converge the lamp calls probably aborted reads failed.
 */
/** The moment a node card's first line dates: the converge the lamp follows. */
export function hostStatusMoment(host) {
  const status = host?.status || "idle";
  if (status === "failed") {
    const op = host?.last_mutating_operation;
    const operationId = op?.operation_id || null;
    if (op?.status === "running") {
      return { status, iso: op.started_at || op.occurred_at || "", stalled: true, operationId };
    }
    return { status, iso: finishedAt(op) || "", stalled: false, operationId };
  }
  if (status === "running") {
    const op = host?.last_operation?.status === "running" ? host.last_operation : host?.last_mutating_operation;
    return { status, iso: op?.started_at || op?.occurred_at || "", check: opAction(op) === "check" };
  }
  return { status, iso: status === "ok" ? host?.last_success_at || "" : "" };
}

export function hostConvergeLabel(host, relative, absolute) {
  const moment = hostStatusMoment(host);
  const { status, iso } = moment;
  if (status === "failed") {
    if (moment.stalled) {
      return {
        text: iso ? `failed ${relative(iso)}` : "failed",
        title: iso ? `Last converge probably aborted, started ${absolute(iso)}` : "Last converge probably aborted",
        status,
      };
    }
    return {
      text: iso ? `failed ${relative(iso)}` : "failed",
      title: iso ? `Last converge failed at ${absolute(iso)}` : "Last converge failed",
      status,
    };
  }
  if (status === "running") {
    const verb = moment.check ? "Check" : "Converge";
    return {
      text: iso ? `running ${relative(iso)}` : "running",
      title: iso ? `${verb} running since ${absolute(iso)}` : `${verb} running`,
      status,
    };
  }
  return { ...hostSuccessLabel(host, relative, absolute), status };
}

/**
 * The last apply against the whole group, for its page. Its own run only: a node's
 * converge is on the node row. Same words as a node: `3h ago`, `failed 2h ago` in
 * red, `running 5m ago` in amber. An apply running past the hour reads failed.
 */
export function inventoryApplyLabel(inventory, relative, absolute, now = Date.now()) {
  const op = inventory?.last_mutating_operation;
  if (!op) return { text: "", title: "No apply against this inventory recorded", status: "idle" };
  const started = op.started_at || op.occurred_at;
  if (op.status === "running") {
    if (isStalled(op, now)) {
      return {
        text: started ? `failed ${relative(started)}` : "failed",
        title: started ? `Last apply probably aborted, started ${absolute(started)}` : "Last apply probably aborted",
        status: "failed",
      };
    }
    return {
      text: started ? `running ${relative(started)}` : "running",
      title: started ? `Apply running since ${absolute(started)}` : "Apply running",
      status: "running",
    };
  }
  const iso = finishedAt(op);
  if (op.status === "failed") {
    return {
      text: iso ? `failed ${relative(iso)}` : "failed",
      title: iso ? `Last apply failed at ${absolute(iso)}` : "Last apply failed",
      status: "failed",
    };
  }
  return {
    text: iso ? relative(iso) : "",
    title: iso ? `Last apply succeeded at ${absolute(iso)}` : "Last apply succeeded",
    status: "ok",
  };
}

function newestIso(values) {
  return (
    values
      .filter(Boolean)
      .slice()
      .sort((a, b) => Date.parse(b) - Date.parse(a))[0] || ""
  );
}

/**
 * When the group's first-line status dates from. A failure is the newest node
 * whose last converge failed; a group with no nodes dates from its own apply.
 * OK is the newest successful converge.
 */
export function inventoryStatusMoment(inventory) {
  const status = inventory?.status || "idle";
  const hosts = inventory?.hosts || [];
  if (status === "running") {
    const live = hosts.find((host) => host.status === "running");
    const op = live
      ? live.last_operation?.status === "running"
        ? live.last_operation
        : live.last_mutating_operation
      : inventory?.last_operation?.status === "running"
        ? inventory.last_operation
        : inventory?.last_mutating_operation;
    return { status, iso: op?.started_at || op?.occurred_at || "" };
  }
  if (status === "failed") {
    const fromNodes = hosts
      .filter((host) => host.status === "failed")
      .map((host) => {
        const op = host.last_mutating_operation;
        const iso = op?.status === "running" ? op.started_at || op.occurred_at || "" : finishedAt(op) || "";
        return { iso, operationId: op?.operation_id || null };
      })
      .filter((row) => row.iso);
    if (fromNodes.length) {
      const iso = newestIso(fromNodes.map((row) => row.iso));
      return { status, iso, operationId: fromNodes.find((row) => row.iso === iso).operationId };
    }
    const own = inventory?.last_mutating_operation;
    const iso = own?.status === "running" ? own.started_at || own.occurred_at : finishedAt(own);
    return { status, iso: iso || "", operationId: own?.operation_id || null };
  }
  if (status === "ok") {
    const times = hosts.map((host) => host.last_success_at);
    const own = inventory?.last_mutating_operation;
    if (own && own.status !== "failed" && own.status !== "running") times.push(finishedAt(own));
    return { status, iso: newestIso(times) };
  }
  return { status: "idle", iso: "" };
}

/** The word after a group's name, as after a stand's: `2 failing`, `failed`, or `running`. */
export function inventoryStatusText(inventory) {
  if (inventory?.status === "running") return "running";
  if (inventory?.status !== "failed") return "";
  const failing = (inventory.hosts || []).filter((host) => host.status === "failed").length;
  return failing ? `${failing} failing` : "failed";
}

/** `address:port` for the node page. The sidebar hover stays the address alone. */
export function hostAddressLabel(host) {
  const address = String(host?.address || "").trim();
  if (!address) return "";
  const port = host?.port;
  if (port === null || port === undefined || port === "") return address;
  return `${address}:${port}`;
}

/** The hover of a host row: its address, then its groups. No port. */
export function hostTitle(host) {
  const groups = (host?.groups || []).join(", ");
  return [host?.address || host?.name, groups].filter(Boolean).join(" · ");
}

function matches(inventory, query) {
  const fields = [
    inventory.name,
    inventory.description,
    ...(inventory.hosts || []).flatMap((host) => [host.name, host.address]),
  ];
  return fields.some((field) => String(field || "").toLowerCase().includes(query));
}

/**
 * Lamp after the probably-aborted rule. A stalled apply is red. A stalled check
 * stops being amber and the lamp falls back to the last apply. Anything else
 * keeps the status the API already computed. The operation itself stays running.
 */
export function ansibleLampStatus(row, now = Date.now()) {
  const last = row?.last_operation;
  const mutating = row?.last_mutating_operation;
  const stalledApply =
    (isStalled(last, now) && opAction(last) === "apply") ||
    (isStalled(mutating, now) && opAction(mutating) === "apply");
  if (stalledApply) return "failed";
  if (isStalled(last, now) && opAction(last) === "check") {
    if (!mutating) return "idle";
    if (mutating.status === "failed" || isStalled(mutating, now)) return "failed";
    if (mutating.status === "running") return "running";
    return "ok";
  }
  return row?.status || "idle";
}

/** One inventory with the probably-aborted rule applied to it and to each node. */
export function paintAnsibleInventory(inventory, now = Date.now()) {
  const hosts = (inventory?.hosts || []).map((host) => ({
    ...host,
    status: ansibleLampStatus(host, now),
  }));
  const last = inventory?.last_operation;
  const mutating = inventory?.last_mutating_operation;
  const liveGroup =
    last?.status === "running" &&
    !isStalled(last, now) &&
    (opAction(last) === "apply" || opAction(last) === "check");
  const stalledGroup =
    (isStalled(last, now) && opAction(last) === "apply") ||
    (isStalled(mutating, now) && opAction(mutating) === "apply");
  let status;
  if (!hosts.length) status = ansibleLampStatus(inventory, now);
  else if (liveGroup || hosts.some((host) => host.status === "running")) status = "running";
  else if (stalledGroup || hosts.some((host) => host.status === "failed")) status = "failed";
  else if (hosts.every((host) => host.status === "ok")) status = "ok";
  else status = "idle";
  return { ...inventory, hosts, status };
}

export function inventoryRows(inventories, query) {
  const needle = String(query || "").trim().toLowerCase();
  return (inventories || [])
    .map((inventory) => paintAnsibleInventory(inventory))
    .filter((inventory) => !needle || matches(inventory, needle))
    .slice()
    .sort((a, b) => byName.compare(a.name, b.name));
}

export function inventoryLampTitle(status) {
  return LAMP_TITLE[status] || "";
}

/**
 * The group lamp from its nodes. `own` is the lamp of the runs against the whole
 * inventory: only `running` counts, unless the inventory has no nodes to roll up.
 * Mirrors the API roll-up for the mock.
 */
export function rollUpInventoryStatus(hostStatuses, own) {
  if (!hostStatuses.length) return own.running ? "running" : own.status;
  if (own.running || hostStatuses.includes("running")) return "running";
  if (hostStatuses.includes("failed")) return "failed";
  return hostStatuses.every((status) => status === "ok") ? "ok" : "idle";
}

function newest(operation) {
  return operation?.finished_at || operation?.occurred_at || null;
}

/**
 * Inventories that are red: the hosts whose last converge failed, newest first.
 * An inventory with no hosts is listed alone when its own last apply failed.
 */
export function failingInventories(inventories) {
  const rows = [];
  for (const inventory of (inventories || []).map((row) => paintAnsibleInventory(row))) {
    const hosts = inventory.hosts || [];
    if (!hosts.length) {
      if (inventory.status === "failed") {
        rows.push({
          inventory: inventory.name,
          nodes: [],
          occurred_at: newest(inventory.last_mutating_operation),
        });
      }
      continue;
    }
    const nodes = hosts
      .filter((host) => host.status === "failed")
      .map((host) => ({ ...host, occurred_at: newest(host.last_mutating_operation) }))
      .sort((a, b) => Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0));
    if (!nodes.length) continue;
    rows.push({ inventory: inventory.name, nodes, occurred_at: nodes[0].occurred_at });
  }
  return rows;
}
