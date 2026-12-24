import { DEFAULT_OPS_DAYS } from "./opsDays.js";

/** Type ids the operations chips can keep on together. `all` is none of these. */
export const OPS_KIND_IDS = ["build", "k8s", "terraform", "ansible", "manual", "test", "tool"];

/** The journal as it opens: today, every type and outcome, no name and no command. */
export const DEFAULT_OPS_FILTERS = {
  tenant: "",
  environment: "",
  status: "all",
  kind: "all",
  stack: "",
  inventory: "",
  scope: "",
  changed: "",
  days: DEFAULT_OPS_DAYS,
  command: "",
  by: "",
};

/** True when the journal is on that opening: Reset has nothing to put back. */
export function opsFiltersAtDefault(filters) {
  return Object.entries(DEFAULT_OPS_FILTERS).every(([key, value]) => filters[key] === value);
}

/** Outcome ids the operations chips can keep on together. */
export const OPS_STATUS_IDS = ["running", "succeeded", "failed"];

/** The outcome row on the journal and on every card's operations list. */
export const OPS_STATUS_OPTIONS = [
  { id: "all", label: "All statuses" },
  { id: "running", label: "Running" },
  { id: "succeeded", label: "Succeeded" },
  { id: "failed", label: "Failed" },
];

/** Address value. Every outcome stays off the address. */
export function opsStatusParam(filter) {
  return !filter || filter === "all" ? "" : filter;
}

/** The same query with the outcome chips written in. `all` drops `status`. */
export function opsStatusQuery(query, status) {
  const next = { ...query };
  const param = opsStatusParam(status);
  if (param) next.status = param;
  else delete next.status;
  return next;
}

const KIND_ALIASES = { apply: "k8s", deployment: "k8s" };

function csvTokens(value) {
  const raw = Array.isArray(value)
    ? value.filter(Boolean).join(",")
    : typeof value === "string"
      ? value
      : "";
  return raw
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
}

function parseChipFilter(value, allowed, aliases = {}) {
  const tokens = csvTokens(value).map((token) => aliases[token] || token);
  if (tokens.length === 1 && tokens[0] === "all") return "all";
  const selected = allowed.filter((id) => tokens.includes(id));
  if (!selected.length || selected.length === allowed.length) return "all";
  return selected.join(",");
}

/** Address or form value → `all` or a stable comma list of type chips. */
export function parseOpsKindFilter(value) {
  return parseChipFilter(value, OPS_KIND_IDS, KIND_ALIASES);
}

/** Address or form value → `all` or a stable comma list of outcome chips. */
export function parseOpsStatusFilter(value) {
  return parseChipFilter(value, OPS_STATUS_IDS);
}

export function isOpsFilterSelected(filter, optionId) {
  if (optionId === "all") return !filter || filter === "all";
  return Boolean(filter) && filter !== "all" && filter.split(",").includes(optionId);
}

function toggleChipFilter(filter, optionId, allowed) {
  if (optionId === "all") return "all";
  const current = !filter || filter === "all" ? [] : filter.split(",");
  const next = current.includes(optionId)
    ? current.filter((id) => id !== optionId)
    : [...current, optionId];
  const ordered = allowed.filter((id) => next.includes(id));
  if (!ordered.length || ordered.length === allowed.length) return "all";
  return ordered.join(",");
}

export function toggleOpsKind(filter, optionId) {
  return toggleChipFilter(filter, optionId, OPS_KIND_IDS);
}

export function toggleOpsStatus(filter, optionId) {
  return toggleChipFilter(filter, optionId, OPS_STATUS_IDS);
}

export function isExactOpsKind(filter, id) {
  return filter === id;
}

/** Types that have a read-only run: a k8s diff or generate, a Terraform diff, an Ansible check. */
const READ_ONLY_KINDS = ["k8s", "terraform", "ansible", "tool"];

/**
 * False only when every selected type is one that never runs read-only (build,
 * test, manual). Non-mutating is then empty by construction, so the journal says so.
 */
export function journalScopeHasReadOnly(kind) {
  if (!kind || kind === "all") return true;
  return kind.split(",").some((id) => READ_ONLY_KINDS.includes(id));
}

/** Sidebar stack click. Diffs stay out until the reader picks All. */
export function sidebarStackQuery(tenant, stackId) {
  return { tenant, kind: "terraform", stack: stackId, scope: "mutating" };
}

/** Sidebar inventory click. Checks stay in: they are most Ansible runs. */
export function sidebarInventoryQuery(name) {
  return { kind: "ansible", inventory: name };
}

/** Statistics Failed vs unsuccessful diffs. Empty is the full Operations feed. */
export const OPS_SCOPE_IDS = ["mutating", "diff"];

export function parseOpsScopeFilter(value) {
  const raw = Array.isArray(value) ? value[0] || "" : typeof value === "string" ? value : "";
  return OPS_SCOPE_IDS.includes(raw) ? raw : "";
}

/** Stack feed chips. Non-mutating is the API's diff/generate scope. */
export function stackScopeParam(choice) {
  if (choice === "mutating") return "mutating";
  if (choice === "readonly") return "diff";
  return "";
}

export function stackScopeChoice(scope) {
  if (scope === "mutating") return "mutating";
  if (scope === "diff") return "readonly";
  return "all";
}

/**
 * Apply outcome, only for a Terraform mutating feed. `true` and `false` are the
 * payload field. Anything else, including a missing value, is every run.
 */
export const OPS_CHANGED_OPTIONS = [
  { id: "all", label: "All" },
  {
    id: "true",
    label: "Changed",
    title:
      "Terraform recorded a resource change, or the Kubernetes manifest differs from the last apply",
  },
  {
    id: "false",
    label: "No changes",
    title:
      "Terraform recorded no resource change, or the Kubernetes manifest matches the last apply",
  },
];

export function parseOpsChangedFilter(value) {
  const raw = Array.isArray(value) ? value[0] || "" : typeof value === "string" ? value : "";
  return raw === "true" || raw === "false" ? raw : "";
}

/** Types whose finished runs record a change flag. */
const CHANGE_FLAG_KINDS = ["terraform", "k8s"];

/**
 * The outcome row shows when every selected type records a change flag, on a
 * mutating feed. Any other type in the selection (or All) would drop its runs
 * from Changed and No changes without a flag to say why.
 */
export function changeFilterVisible(kind, scope) {
  if (scope !== "mutating" || !kind || kind === "all") return false;
  return kind.split(",").every((id) => CHANGE_FLAG_KINDS.includes(id));
}
