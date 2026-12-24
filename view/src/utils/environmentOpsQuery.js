import { opsDaysParam } from "./opsDays.js";

/** The page calls it k8s; the event log, and so the API, calls it deployment. */
const API_KIND = {
  k8s: "deployment",
  build: "build",
  terraform: "terraform",
  ansible: "ansible",
  test: "test",
  manual: "manual",
  tool: "tool",
};

/** Chip list (`k8s,test`) → the event families the operations feed filters on. */
export function operationsKindParam(kind) {
  if (!kind || kind === "all") return "";
  return kind
    .split(",")
    .map((id) => API_KIND[id])
    .filter(Boolean)
    .join(",");
}

/**
 * Stand card. A build names an image, not this environment, so it is not here.
 * Terraform changes a tenant, not this environment.
 */
const ENV_FEED_KIND_IDS = ["k8s", "manual", "test", "tool"];

/** `all` and a leftover terraform chip both mean every stand kind except terraform. */
export function environmentFeedKind(kind) {
  const selected = !kind || kind === "all" ? [] : kind.split(",").filter((id) => ENV_FEED_KIND_IDS.includes(id));
  return (selected.length ? selected : ENV_FEED_KIND_IDS).join(",");
}

/**
 * One page of a stand's operations. `kind` is applied by the API, so the
 * page is tests (or whichever chips are on), not a slice of every type.
 */
export function environmentOpsSearch({ touching, days, kind, status, limit, offset = 0, tz = "UTC" }) {
  const query = new URLSearchParams({
    touching,
    days: opsDaysParam(days),
    tz,
    limit: String(limit),
    offset: String(offset),
  });
  const apiKind = operationsKindParam(environmentFeedKind(kind));
  if (apiKind) query.set("kind", apiKind);
  if (status && status !== "all") query.set("status", status);
  return query.toString();
}
/**
 * An environment filter is that stand. Terraform changes a tenant, so the
 * Terraform chip does not stay on beside it. Several other kinds stay.
 */
export function kindBesideEnvironment(kind, environment) {
  if (!environment || !kind || kind === "all") return kind || "all";
  const parts = kind.split(",").filter(Boolean);
  const kept = parts.filter((id) => id !== "terraform");
  if (kept.length === parts.length) return kind;
  return kept.length ? kept.join(",") : "all";
}
