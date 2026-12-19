/** Secret rows safe to draw: a name and key names. Values never have a field. */
export function manifestSecrets(rows) {
  if (!Array.isArray(rows)) return [];
  const seen = new Set();
  const out = [];
  for (const row of rows) {
    if (!row || typeof row.name !== "string") continue;
    const name = row.name.trim();
    if (!name || name.length > 253 || seen.has(name)) continue;
    const keys = [];
    for (const key of Array.isArray(row.keys) ? row.keys : []) {
      if (typeof key !== "string") continue;
      const text = key.trim();
      if (!text || text.length > 253 || keys.includes(text)) continue;
      keys.push(text);
    }
    keys.sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
    seen.add(name);
    out.push({ name, keys });
  }
  out.sort((a, b) =>
    a.name.localeCompare(b.name, undefined, { sensitivity: "base", numeric: true })
  );
  return out;
}

/**
 * Secrets of one stand grouped by the service whose manifest names them.
 * The link is the snapshot's own (stand, service, secret): nothing is joined
 * by name to the Secrets Manager list, which carries no service.
 */
export function standSecretsByService(services) {
  const out = [];
  for (const row of Array.isArray(services) ? services : []) {
    if (!row?.service) continue;
    const secrets = manifestSecrets(row.secrets);
    if (secrets.length) out.push({ service: row.service, secrets });
  }
  return out;
}

const SEARCH_LIMIT = 10;

/**
 * Search hits for a secret, by secret name or key name. A stand secret opens
 * its service on that stand; a tenant secret opens the tenant in the Catalog.
 * Names and key names only: values never reach this module.
 */
export function secretSearchItems(query, { snapshotsByEnv = {}, tenantRows = [] } = {}) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return [];
  const hit = (secret) =>
    secret.name.toLowerCase().includes(q) || secret.keys.some((key) => key.toLowerCase().includes(q));
  const out = [];
  for (const [envName, index] of Object.entries(snapshotsByEnv)) {
    for (const group of standSecretsByService(index?.services)) {
      for (const secret of group.secrets.filter(hit)) {
        out.push({
          key: `secret-${envName}-${group.service}-${secret.name}`,
          kind: "secret",
          label: secret.name,
          meta: `${group.service} · ${envName}`,
          to: { name: "service-in-env", params: { envName, serviceName: group.service } },
        });
      }
    }
  }
  for (const row of Array.isArray(tenantRows) ? tenantRows : []) {
    if (!row?.tenant || typeof row.secret_name !== "string") continue;
    const secret = { name: row.secret_name, keys: Array.isArray(row.keys) ? row.keys.filter((k) => typeof k === "string") : [] };
    if (!hit(secret)) continue;
    out.push({
      key: `tenant-secret-${row.tenant}-${row.secret_name}`,
      kind: "secret",
      label: row.secret_name,
      meta: `tenant ${row.tenant}`,
      to: { name: "catalog", query: { tab: "tenants", tenant: row.tenant } },
    });
  }
  return out.slice(0, SEARCH_LIMIT);
}
