/** Catalog rubrics in the order they are used: k8s, terraform, ansible first; Versions is read least. */
export const CATALOG_TABS = [
  { id: "services", label: "Services" },
  { id: "stacks", label: "Stacks" },
  { id: "ansible", label: "Ansible" },
  { id: "tenants", label: "Tenants & secrets" },
  { id: "stands", label: "Stands" },
  { id: "users", label: "Users" },
  { id: "ceph", label: "Ceph" },
  { id: "versions", label: "Versions" },
];

const IDS = new Set(CATALOG_TABS.map((tab) => tab.id));
const first = (value) => (Array.isArray(value) ? value[0] : value);

/**
 * `?tab=` picks the rubric. A link that names a tenant (search, an old
 * bookmark) lands on Tenants, where that tenant opens. Junk is Services.
 */
export function parseCatalogTab(query) {
  const tab = first(query?.tab);
  if (typeof tab === "string" && IDS.has(tab)) return tab;
  if (typeof first(query?.tenant) === "string" && first(query?.tenant)) return "tenants";
  return "services";
}

/** A rubric link drops the day window and anything that belonged to another rubric. */
export function catalogTabQuery(query, id) {
  const next = { tab: id };
  if (id === "tenants" && first(query?.tenant)) next.tenant = first(query.tenant);
  return next;
}
