/** Findings sections: k8s, terraform, ansible, then tests. Drift is the nightly scan; the rest are still failing. */
export const FINDINGS_TABS = [
  { id: "kubernetes", label: "k8s", title: "Namespaces still failing" },
  { id: "drift", label: "Terraform drift", title: "Stacks the nightly scan did not call clean" },
  { id: "terraform", label: "Terraform failing", title: "Stacks whose last deploy or destroy failed" },
  { id: "ansible", label: "Ansible failing", title: "Inventories with a node whose last converge failed" },
  { id: "tests", label: "Tests", title: "Test namespaces still failing" },
];

const IDS = new Set(FINDINGS_TABS.map((tab) => tab.id));
const first = (value) => (Array.isArray(value) ? value[0] : value);

/** `?tab=` picks the section. Junk and a missing tab are Drift. */
export function parseFindingsTab(query) {
  const tab = first(query?.tab);
  if (typeof tab === "string" && IDS.has(tab)) return tab;
  return "drift";
}

/** A section link keeps the rest of the address and sets `tab`. */
export function findingsTabQuery(query, id) {
  return { ...(query || {}), tab: id };
}

/** True when `query` is empty or any name contains it, case-insensitive. */
export function matchesNameQuery(query, parts) {
  const needle = String(query || "").trim().toLowerCase();
  if (!needle) return true;
  return (parts || []).some((part) => String(part || "").toLowerCase().includes(needle));
}
