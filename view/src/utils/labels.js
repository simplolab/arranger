/**
 * The visible name of every section and of the one entity the app is about.
 * Templates and router titles read these; a second spelling elsewhere is the
 * six-words-for-one-thing problem again (`test/labels.test.js` scans for it).
 */
export const LABELS = {
  journal: "Journal",
  operations: "Operations",
  findings: "Findings",
  runs: "Audit log",
  catalog: "Catalog",
  statistics: "Statistics",
  taskRunner: "Operator",
  environment: "Environment",
  collapseAll: "Collapse all",
};

const APP = "Arranger View";

export function pageTitle(label) {
  return `${label} — ${APP}`;
}

/** Spellings that used to name these sections or the environment. */
export const LEGACY_LABELS = ["Places", "Tenants / environments", "CLI tasks"];
