/** Facts for the Catalog tab tenant directory. Empty when the tenant has none. */

function naturalNameCompare(a, b) {
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
}

const ADDRESS_FIELDS = [
  ["cidr", "subnet"],
  ["gateway", "gateway"],
  ["controlplane_vip", "cp"],
  ["controlplane_public_address", "cp public"],
  ["ingress_public_address", "ingress"],
  ["ingress_internal_address", "ingress internal"],
  ["ingress_external_address", "ingress external"],
  ["metallb_range", "metallb"],
];

function line(key, label, value, copy = value) {
  return { key, label, value: String(value), copy };
}

function clusterVnets(vnets) {
  const rows = Array.isArray(vnets) ? vnets.filter(Boolean) : [];
  const kube = rows.filter((vnet) => vnet.controlplane_vip);
  return kube.length ? kube : rows;
}

function sizeValue(network) {
  const parts = [];
  const masters = network.masters;
  if (masters && Number.isInteger(masters.replicas)) {
    parts.push(`${masters.replicas} masters`);
  }
  const groups = Array.isArray(network.worker_groups) ? network.worker_groups : [];
  for (const group of groups) {
    if (!group || !Number.isInteger(group.count)) continue;
    const name = group.flavor || group.name;
    if (!name) continue;
    parts.push(`${name}×${group.count}`);
  }
  return parts.join(" · ");
}

export function tenantDirectoryLines(tenant) {
  if (!tenant || typeof tenant !== "object") return [];
  const lines = [];
  if (tenant.cluster_name) lines.push(line("cluster", "cluster", tenant.cluster_name));
  if (Array.isArray(tenant.tf_stacks) && tenant.tf_stacks.length) {
    lines.push(line("stacks", "stacks", tenant.tf_stacks.join(", "), false));
  }
  const network = tenant.network;
  if (network && typeof network === "object") {
    clusterVnets(network.vnets).forEach((vnet, index) => {
      const prefix = index ? `${index}-` : "";
      for (const [field, label] of ADDRESS_FIELDS) {
        if (!vnet[field]) continue;
        lines.push(line(`${prefix}${field}`, label, vnet[field]));
      }
      if (vnet.public_net) {
        lines.push(line(`${prefix}public_net`, "public net", vnet.public_net, false));
      }
    });
    const nats = Array.isArray(network.load_balancer_nat) ? network.load_balancer_nat : [];
    for (const nat of nats) {
      if (!nat || !nat.public_address) continue;
      const pair = nat.private_address
        ? `${nat.public_address} → ${nat.private_address}`
        : nat.public_address;
      lines.push(line(`nat-${nat.name || nat.public_address}`, nat.name || "nat", pair, nat.public_address));
    }
    const size = sizeValue(network);
    if (size) lines.push(line("size", "size", size, false));
  }
  const versions = tenant.tf_versions;
  if (versions && typeof versions === "object") {
    const bits = [];
    if (versions.kubernetes_version) bits.push(`k8s ${versions.kubernetes_version}`);
    if (versions.talos_version) bits.push(`talos ${versions.talos_version}`);
    if (bits.length) lines.push(line("versions", "versions", bits.join(" · "), false));
  }
  return lines;
}

function appliedAt(value) {
  if (typeof value !== "string" || !value) return "";
  return Number.isFinite(Date.parse(value)) ? value : "";
}

/**
 * Secret names, key names, and the last successful apply time per tenant.
 * Only `secret_name`, `keys`, and a parseable `applied_at` are read.
 */
function secretsByTenant(rows) {
  const byTenant = new Map();
  for (const row of Array.isArray(rows) ? rows : []) {
    if (!row || !row.tenant || !row.secret_name) continue;
    const prefix = `${row.tenant}/`;
    const name = row.secret_name.startsWith(prefix)
      ? row.secret_name.slice(prefix.length)
      : row.secret_name;
    const keys = (Array.isArray(row.keys) ? row.keys : [])
      .filter((key) => typeof key === "string" && key)
      .sort(naturalNameCompare);
    if (!byTenant.has(row.tenant)) byTenant.set(row.tenant, []);
    byTenant.get(row.tenant).push({ name, keys, appliedAt: appliedAt(row.applied_at) });
  }
  for (const list of byTenant.values()) {
    list.sort((a, b) => naturalNameCompare(a.name, b.name));
  }
  return byTenant;
}

/** How many secrets are recorded, and across how many tenants. */
export function deployedSecretSummary(rows) {
  const tenants = new Set();
  let secrets = 0;
  for (const row of Array.isArray(rows) ? rows : []) {
    if (!row || !row.tenant || !row.secret_name) continue;
    secrets += 1;
    tenants.add(row.tenant);
  }
  return { secrets, tenants: tenants.size };
}

/**
 * Secrets whose name or any key name contains `query`, case-insensitive.
 * `hits` are the matching key names, so a match on a key can be shown open.
 */
/** Tenant cards whose name contains `query`, case-insensitive. An empty query keeps every card. */
export function filterTenantCards(cards, query) {
  const needle = String(query || "").trim().toLowerCase();
  const list = Array.isArray(cards) ? cards : [];
  if (!needle) return list;
  return list.filter((card) => String(card?.name || "").toLowerCase().includes(needle));
}

export function filterSecrets(secrets, query) {
  const needle = String(query || "").trim().toLowerCase();
  const list = Array.isArray(secrets) ? secrets : [];
  if (!needle) return list.map((secret) => ({ ...secret, hits: [] }));
  const found = [];
  for (const secret of list) {
    const hits = secret.keys.filter((key) => key.toLowerCase().includes(needle));
    if (hits.length || secret.name.toLowerCase().includes(needle)) {
      found.push({ ...secret, hits });
    }
  }
  return found;
}

export function tenantDirectoryCards(tenants, secretRows = []) {
  const secrets = secretsByTenant(secretRows);
  return (Array.isArray(tenants) ? tenants : [])
    .filter((tenant) => tenant && tenant.name && tenant.is_active !== false)
    .map((tenant) => ({
      name: tenant.name,
      description: String(tenant.description || "").trim(),
      lines: tenantDirectoryLines(tenant),
      secrets: secrets.get(tenant.name) || [],
    }))
    .sort((a, b) => a.name.localeCompare(b.name, "en", { numeric: true }));
}
