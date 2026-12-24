import { isReadOnlyAction } from "./mutatingCounts.js";
import { VACANT_TTL_DAYS, VACANT_TTL_ENVIRONMENTS } from "@/utils/runtimeConfig";
import { RELEASE_SLOT_LABELS } from "@/utils/releaseSlot";
import { CLAIM_LABELS } from "@/utils/standClaim";
import {
  failingDeployedServices,
  isLampChange,
  isRunningLamp,
  isValidationFailure,
  stackLampOperation,
  standLamp,
} from "@/utils/standLamp";

export { isValidationFailure };
import { vacantClock } from "@/utils/vacantClock";
import { cleanImageTags, isGitShaTag, isSemverTag } from "@/utils/gitlabRef";

export {
  ARRANGER_GITLAB_REPO,
  gitlabHref,
  gitlabHrefForImageTag,
  gitlabRepoForService,
  gitlabRepoFromUrls,
  gitlabRepoLabel,
  gitlabRepoLinks,
  gitlabTreeHref,
  imageGitSha,
} from "@/utils/gitlabRef";

export function formatTime(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export function relativeTime(iso, now = Date.now()) {
  if (!iso) return "—";
  const diff = now - Date.parse(iso);
  const minute = 60000;
  const hour = 60 * minute;
  const day = 24 * hour;
  if (diff < minute) return "just now";
  if (diff < hour) return `${Math.round(diff / minute)}m ago`;
  if (diff < day) return `${Math.round(diff / hour)}h ago`;
  return `${Math.round(diff / day)}d ago`;
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** Whether an operation (or ISO timestamp) falls inside the last `days` days. */
export function isWithinDays(opOrIso, days, now = Date.now()) {
  const iso = typeof opOrIso === "string" ? opOrIso : opOrIso?.occurred_at || opOrIso?.started_at;
  const at = Date.parse(iso);
  return Number.isFinite(at) && now - at < days * DAY_MS;
}

/** First seven characters of an arranger git sha, for list rows. */
export function shortGitRef(sha) {
  if (!sha) return null;
  return sha.length > 7 ? sha.slice(0, 7) : sha;
}

/**
 * Laptop runs are `local:<who>` when mode is already local. Slack is stored
 * as `slack:<who>`. Pipeline tokens and names that already have a prefix stay.
 * GitLab runner OS users (`gitlab-ci-temp`) are the pipeline, shown as
 * `gitlab-ci` — including old rows already stored as `local:gitlab-ci-temp`.
 */
export function channelInitiator(initiator, mode) {
  if (initiator == null) return initiator;
  const name = String(initiator).trim();
  if (!name) return "";
  const lower = name.toLowerCase();
  const bare = lower.startsWith("local:") ? name.slice(6) : name;
  if (bare.toLowerCase().startsWith("gitlab-ci")) return "gitlab-ci";
  if (lower.startsWith("slack:") || lower.startsWith("local:")) return name;
  if (lower === "gitlab-ci" || lower === "codebuild") return name;
  if (mode === "local") return `local:${name}`;
  return name;
}

const HIDDEN_IMAGE_TAGS = new Set(["latest", "undefined"]);
const MAX_VISIBLE_IMAGE_TAGS = 2;

/** CI branch tags (`feat/x` → `feat_x`) and similar — too wide for a list row. */
function isBranchTag(tag) {
  return /[_/]/.test(tag) && !isSemverTag(tag);
}

function uniqueInOrder(tags) {
  const seen = new Set();
  const out = [];
  for (const tag of tags) {
    if (seen.has(tag)) continue;
    seen.add(tag);
    out.push(tag);
  }
  return out;
}

/**
 * Compact pills for a service row: version, then git sha, at most two.
 * The env-name floating tag and branch tags stay in the hover title.
 */
export function visibleImageTags(tags, environmentName) {
  if (!Array.isArray(tags)) return [];
  const env = environmentName ? String(environmentName).toLowerCase() : "";
  const cleaned = tags
    .map((tag) => String(tag).trim())
    .filter((value) => value && !HIDDEN_IMAGE_TAGS.has(value.toLowerCase()));
  const compact = cleaned.filter(
    (value) => (!env || value.toLowerCase() !== env) && !isBranchTag(value)
  );
  const ranked = uniqueInOrder([
    ...compact.filter(isSemverTag),
    ...compact.filter(isGitShaTag),
    ...compact.filter((tag) => !isSemverTag(tag) && !isGitShaTag(tag)),
  ]);
  if (ranked.length) return ranked.slice(0, MAX_VISIBLE_IMAGE_TAGS);
  const leftover = uniqueInOrder(cleaned).sort((a, b) => a.length - b.length);
  return leftover.slice(0, 1);
}

/**
 * Tags the row has no space for: the env name, a branch, anything past the
 * pill limit. `latest` and `undefined` say nothing about the build, so they
 * stay out of the count and only appear in the full hover title.
 */
export function hiddenImageTags(tags, environmentName) {
  const shown = new Set(visibleImageTags(tags, environmentName));
  return cleanImageTags(tags).filter(
    (tag) => !shown.has(tag) && !HIDDEN_IMAGE_TAGS.has(tag.toLowerCase())
  );
}

/** Every tag the image carries, one per line, for a hover title. `latest` is left out. */
export function imageTagsTitle(tags) {
  const all = cleanImageTags(tags).filter((tag) => !HIDDEN_IMAGE_TAGS.has(tag.toLowerCase()));
  if (!all.length) return null;
  return `Image tags:\n${all.join("\n")}`;
}

export function formatDuration(ms) {
  if (ms === null || ms === undefined) return null;
  if (ms < 1000) return `${ms}ms`;
  const seconds = Math.round(ms / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return rest ? `${minutes}m ${rest}s` : `${minutes}m`;
}

/**
 * CodeBuild without a Slack user, and gitlab-ci, are pipelines. Slack
 * `slack:<user>` and laptop `local:<user>` are people. Mode is still
 * codebuild for Slack, so `automated` is true — the prefix must win first.
 * Old GitLab rows may still say `local:gitlab-ci-temp`.
 */
export function isPipelineInitiator(row) {
  const name = String(row?.initiator || "")
    .trim()
    .toLowerCase();
  if (!name) return false;
  const bare = name.startsWith("local:") ? name.slice(6) : name;
  if (bare.startsWith("gitlab-ci") || bare === "codebuild" || bare.includes("codebuild")) {
    return true;
  }
  if (name.startsWith("slack:") || name.startsWith("local:")) return false;
  return Boolean(row.automated);
}

/** Operation status in the vocabulary of the environment lamp. */
export function statusDot(status) {
  if (status === "succeeded" || status === "ok") return "ok";
  if (status === "failed") return "failed";
  if (status === "running") return "running";
  return "idle";
}

const STALL_AFTER_MS = 1 * 60 * 60 * 1000;

/**
 * Still "running" in the event log, but no finish for an hour — usually a
 * killed job that never wrote a terminal event. Display-only; status stays running.
 */
export function isProbablyStalled(op, now = Date.now()) {
  if (!op || op.status !== "running") return false;
  const started = Date.parse(op.started_at || op.occurred_at);
  if (!Number.isFinite(started)) return false;
  return now - started >= STALL_AFTER_MS;
}

/**
 * Outcome for filters and lamps. Stalled running jobs read as failed; the
 * event log is left alone — there was never a finish event.
 */
export function displayStatus(op) {
  if (isProbablyStalled(op)) return "failed";
  return op?.status || null;
}

/** A read-only operation must not paint a lamp red or green. */
export function isReadOnlyOp(op) {
  return isJournalReadOnly(op);
}

/** Same cut the feed's scope uses: diffs, synth, generate and an Ansible check, not apply/deploy/build/test. */
export function isJournalReadOnly(op) {
  if (operationKind(op || {}) === "tool") return op.payload?.read_only === true;
  const action = op?.action || op?.payload?.action;
  return isReadOnlyAction(action);
}

/** Environment lamp follows the last apply or delete. A test does not paint it. */
export function environmentLamp(env) {
  const last = env?.lastOp || env?.last_operation;
  if (last?.status === "running" && !isProbablyStalled(last) && isRunningLamp(last)) {
    return "running";
  }
  if (isProbablyStalled(last) && isLampChange(last)) return "failed";
  const recorded = env?.last_mutating_operation;
  const mutating = isLampChange(recorded) ? recorded : isLampChange(last) ? last : null;
  if (isProbablyStalled(mutating)) return "failed";
  if (!mutating) return "idle";
  if (mutating.status === "failed") return "failed";
  if (mutating.status === "running") return "running";
  return "ok";
}

/**
 * Stand lamp. Red when any deployed service still has a failed last apply,
 * even if a later apply of other services succeeded.
 */
export function environmentStandStatus(env, store) {
  const name = env?.name;
  const snapshotKnown = Boolean(name && store.liveK8sStateByEnv[name]);
  const deployed = snapshotKnown
    ? store.deployedServices(name).map((row) => row.service)
    : [];
  const failing = failingDeployedServices(name, deployed, store.redServices, { snapshotKnown });
  return {
    status: standLamp(environmentLamp(env), failing.length),
    failing,
    snapshotKnown,
    deployedCount: deployed.length,
  };
}

/** Same lamp for a terraform stack in one tenant. Missing activity is idle. */
export function stackLamp(stack, tenant) {
  const last = stack?.last_by_tenant?.[tenant];
  if (!last) return "idle";
  return environmentLamp({
    last_operation: stackLampOperation(last.last_operation),
    last_mutating_operation: last.last_mutating_operation,
  });
}

const STACK_LAMP_TITLE = {
  ok: "Last deploy or destroy succeeded",
  failed: "Last deploy or destroy failed",
  running: "A terraform run is in progress",
  idle: "No deploy or destroy in 90 days",
};

/** Hover on a stack dot. A green dot has no word next to it. */
export function stackLampTitle(status) {
  return STACK_LAMP_TITLE[status] || "";
}

/**
 * The nightly scan's counts, in the short names the card renders.
 *
 * The API counts stacks and resources separately, so its `infra_drift_stacks`
 * is what belongs on a "changed outside" line -- never `infra_drift_resources`.
 */
export function driftCounts(run) {
  const at = (key) => (Number.isFinite(run?.[key]) ? run[key] : 0);
  return {
    scanned: at("stacks_scanned"),
    clean: at("stacks_clean"),
    drift: at("stacks_drift"),
    error: at("stacks_error"),
    running: at("stacks_running"),
    skipped: at("stacks_skipped"),
    infra_drift: at("infra_drift_stacks"),
    pending_changes: at("pending_changes_stacks"),
  };
}

function resourceCount(count) {
  if (!count) return "some resources";
  return count === 1 ? "1 resource" : `${count} resources`;
}

/**
 * What the scan found for one stack, as badges.
 *
 * Never a lamp state: a read-only scan must not repaint the status dot, so
 * infra drift is solid violet (**changed outside**) and pending changes pale
 * violet (**not deployed**), and neither is red. See
 * docs/specs/terraform-drift.md.
 */
export function driftBadges(row) {
  if (!row) return [];
  const out = [];
  if (row.infra_drift) {
    const count = row.infra_drift_resources || 0;
    out.push({
      kind: "infra",
      label: count ? `changed outside ${count}` : "changed outside",
      title: `Changed outside Arranger: ${resourceCount(count)} no longer match recorded state`,
    });
  }
  if (row.pending_changes) {
    const count = row.pending_change_resources || 0;
    out.push({
      kind: "pending",
      label: count ? `not deployed ${count}` : "not deployed",
      title: `Not deployed: ${resourceCount(count)} merged but not applied`,
    });
  }
  if (row.drift_status === "error") {
    out.push({
      kind: "error",
      label: "scan failed",
      title: row.error_type || "The nightly scan could not answer for this stack",
    });
  }
  if (row.drift_status === "clean") {
    out.push({
      kind: "sync",
      label: "in sync",
      title: "Scanned last night: live infrastructure, recorded state and merged code all agree",
    });
  }
  if (row.drift_status === "skipped") {
    out.push({
      kind: "skipped",
      label: "excluded",
      title: row.skip_reason || "The nightly scan holds this stack out by name",
    });
  }
  return out;
}

/**
 * The `<kind>.<action>` key the statistics endpoint groups operations by.
 *
 * Builds carry no action, so they stay a bare `build`.
 */
export function operationSeries(op) {
  const kind = operationKind(op);
  if (kind === "manual") return "manual";
  const action = op.payload ? op.payload.action : op.action;
  return action ? `${kind}.${action}` : kind;
}

/** build | deployment | terraform | test, from the event type prefix. */
export function operationKind(op) {
  return String(op.event_type || "").split(".")[0];
}

export function isBuildOperation(op) {
  return operationKind(op) === "build";
}

/**
 * Service page opened on a stand: this stand's deploys, plus builds and other
 * runs that name no stand. Applies that name a different environment are out.
 * Terraform changes a tenant, so it is not a run of this service.
 */
export function operationMatchesServiceOnStand(op, stand) {
  if (!stand) return true;
  if (operationKind(op) === "terraform") return false;
  if (isBuildOperation(op)) return true;
  const env = op?.payload?.environment;
  return !env || env === stand;
}

/** Docker/ECR name a build event recorded, or empty. */
export function buildImageName(op) {
  const name = op?.payload?.image_name || op?.payload?.image;
  return typeof name === "string" ? name.trim() : "";
}

/**
 * Image tags a build pushed. The tag it was asked for comes first, then
 * `additional_tags`, then whatever the finish recorded in `result.tags`.
 * `latest` names whatever was pushed last, so it is left out.
 */
export function buildImageTags(op) {
  const tags = [];
  const add = (raw) => {
    const tag = String(raw || "").trim();
    if (!tag || HIDDEN_IMAGE_TAGS.has(tag.toLowerCase()) || tags.includes(tag)) return;
    tags.push(tag);
  };
  add(op?.payload?.tag);
  for (const tag of op?.payload?.additional_tags || []) add(tag);
  for (const tag of op?.payload?.result?.tags || []) add(tag);
  return tags;
}

/**
 * Operations page type filter. `k8s` (and the old `apply` alias) is every
 * deployment: apply, delete and diff together.
 */
export function matchesOpsKind(op, kind) {
  if (!kind || kind === "all") return true;
  const wanted = String(kind)
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
  if (!wanted.length) return true;
  const eventKind = operationKind(op);
  return wanted.some((token) => {
    if (token === "k8s" || token === "apply" || token === "deployment") {
      return eventKind === "deployment";
    }
    return eventKind === token;
  });
}

/**
 * Tenant/environment scope for the operations page.
 *
 * An environment filter is that stand. Terraform names a tenant, so it stays
 * out. A tenant filter still keeps that tenant's terraform.
 */
export function matchesOpsScope(op, { tenant, environment, tenantOfEnv }) {
  if (!tenant && !environment) return true;
  const opEnv = op.payload?.environment || "";
  const opTenant = op.payload?.tenant || tenantOfEnv(opEnv) || "";

  if (operationKind(op) === "terraform") {
    if (environment) return false;
    return !tenant || opTenant === tenant;
  }
  if (environment) return opEnv === environment;
  if (tenant) return tenantOfEnv(opEnv) === tenant || opTenant === tenant;
  return true;
}

/**
 * One colour per kind of operation, shared by the feed and the charts.
 *
 * A reader who learns that violet means terraform on `/stats` should not have
 * to learn it again in the feed, so both surfaces read this table.
 */
export const SERIES_STYLE = {
  "deployment.apply": { label: "k8s apply", swatch: "bg-blue-500", pill: "action-apply" },
  "deployment.delete": { label: "k8s delete", swatch: "bg-slate-400", pill: "action-delete" },
  "deployment.diff": { label: "k8s diff", swatch: "bg-blue-200", pill: "action-k8s-diff" },
  "deployment.generate": { label: "k8s generate", swatch: "bg-blue-200", pill: "action-k8s-diff" },
  "terraform.deploy": { label: "tf deploy", swatch: "bg-violet-500", pill: "action-tf-deploy" },
  "terraform.synth": { label: "tf synth", swatch: "bg-violet-300", pill: "action-tf-diff" },
  "terraform.diff": { label: "tf diff", swatch: "bg-violet-200", pill: "action-tf-diff" },
  "terraform.destroy": { label: "tf destroy", swatch: "bg-rose-400", pill: "action-tf-destroy" },
  "ansible.apply": { label: "ansible apply", swatch: "bg-fuchsia-500", pill: "action-ansible-apply" },
  "ansible.check": { label: "ansible check", swatch: "bg-fuchsia-200", pill: "action-ansible-check" },
  build: { label: "build", swatch: "bg-emerald-400", pill: "action-build" },
  manual: { label: "manual", swatch: "bg-orange-500", pill: "action-other" },
  "test.smoke": { label: "test smoke", swatch: "bg-amber-400", pill: "action-test" },
  "test.ksp": { label: "test ksp", swatch: "bg-amber-400", pill: "action-test" },
  "test.run": { label: "test", swatch: "bg-amber-400", pill: "action-test" },
};

/** Colour by what was done; how it ended is the lamp next to it. */
export function actionClass(op) {
  if (isValidationFailure(op)) return "action-validation";
  if (operationKind(op) === "tool") return "action-tool";
  return SERIES_STYLE[operationSeries(op)]?.pill || "action-other";
}

/** Enough of a manual mutate to recognise it: command, target, ticket. */
export function manualSummary(op) {
  if (operationKind(op) !== "manual") return "";
  const action = op.payload?.action || "";
  const target = op.payload?.target || "";
  if (action && target) return `${action} · ${target}`;
  return action || target;
}

export function jiraBrowseUrl(issue) {
  const base = globalThis.__ARRANGER_VIEW__?.jiraUrl;
  if (!issue || !/^https?:\/\//i.test(base)) return null;
  return `${base.replace(/\/$/, "")}/browse/${encodeURIComponent(issue)}`;
}

/**
 * What happened, worded exactly as the chart legend words it, so "tf deploy" on
 * `/stats` and "tf deploy" in the feed are visibly the same thing.
 */
export function operationTitle(op) {
  if (operationKind(op) === "tool") return [op.payload?.tool, op.payload?.action].filter(Boolean).join(" ") || "tool";
  if (isValidationFailure(op)) return "validation error";
  const series = operationSeries(op);
  return SERIES_STYLE[series]?.label || series;
}

/**
 * Payload with its service list alphabetised.
 *
 * The list arrives in whatever order the CLI invocation carried, which is
 * unreadable once a deploy names thirty services and gives no way to check
 * whether the one you care about was included.
 */
export function readablePayload(payload) {
  if (!payload || !payload.services) return payload;
  return { ...payload, services: [...payload.services].sort() };
}

/** The label every unclaimed environment carries, per the metadata schema. */
export const DEFAULT_OWNER = "devops";

const MAX_VACANT_TTL_DAYS = 30;

/** Days until unused: label `ttl` if it is an integer 1–30, otherwise `VACANT_TTL_DAYS`. */
export function vacantTtlDays(env) {
  const parsed = Number(env?.labels?.ttl);
  if (Number.isInteger(parsed) && parsed >= 1 && parsed <= MAX_VACANT_TTL_DAYS) {
    return parsed;
  }
  return VACANT_TTL_DAYS;
}

/**
 * Unused long enough to take. View-only: nothing is written to labels.
 *
 * Clock is the newer of the last apply/delete and the `taken_at` claim
 * (`vacantClock`), or first catalog sighting if there never was either.
 */
export function environmentIsVacant(env, now = Date.now()) {
  if (!env?.name || !VACANT_TTL_ENVIRONMENTS.has(env.name)) return false;
  const start = vacantClock(env);
  if (start === null) return false;
  return now - start >= vacantTtlDays(env) * DAY_MS;
}

/**
 * Who owns an environment, straight from the `owned_by` label operators set.
 *
 * Never guessed from the last initiator: running a deploy somewhere does not
 * make you responsible for it, and a guess shown as ownership sends people to
 * the wrong person.
 */
export function environmentOwner(env) {
  const owner = env?.labels?.owned_by;
  return { name: owner || DEFAULT_OWNER, claimed: Boolean(owner) && owner !== DEFAULT_OWNER };
}

/**
 * Label pairs worth showing next to an environment, owner excluded because it
 * has its own line. Values are arbitrary JSON, so anything but a string is
 * printed as JSON rather than as "[object Object]".
 */
export function extraLabels(env) {
  return Object.entries(env?.labels || {})
    .filter(([key]) => key !== "owned_by" && !RELEASE_SLOT_LABELS.has(key) && !CLAIM_LABELS.has(key))
    .map(([key, value]) => [key, typeof value === "string" ? value : JSON.stringify(value)]);
}

/** Docker image names this service's catalog repos record. */
export function catalogImageNames(repos) {
  const names = new Set();
  for (const row of Array.isArray(repos) ? repos : []) {
    const extras = Array.isArray(row.aux_images) ? row.aux_images : [];
    for (const blob of [row.image, row.migrations_image, ...extras]) {
      const name = blob?.image_name;
      if (name) names.add(name);
    }
  }
  return names;
}

/**
 * Whether a journal row belongs on a service page: named in `services`,
 * named in `manifest_state_records` (CodeBuild all-services applies), or
 * its image is this service name or a catalog image of it. Terraform is a
 * tenant change, so it does not belong on the service page.
 */
export function operationMatchesService(op, serviceName, imageNames) {
  if (!serviceName) return true;
  if (operationKind(op) === "terraform") return false;
  const payload = op?.event_type ? op.payload : op;
  const services = payload?.services || [];
  if (Array.isArray(services) && services.includes(serviceName)) return true;
  const records = payload?.manifest_state_records;
  if (
    Array.isArray(records) &&
    records.some((row) => row && row.service === serviceName)
  ) {
    return true;
  }
  const names = [payload?.image_name || payload?.image, payload?.result?.image_name];
  return names.some((image) => image && (image === serviceName || imageNames.has(image)));
}

/**
 * env3 before env22. Plain string sort puts env22 first because "2" < "3".
 */
export function naturalNameCompare(a, b) {
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
}

/** When that environment last ran an operation, or 0 if never. */
export function lastOperationMs(env) {
  const iso = env?.last_operation?.occurred_at || env?.lastOp?.occurred_at;
  const at = Date.parse(iso);
  return Number.isFinite(at) ? at : 0;
}

/** Newer last operation first. Same clock as the line on the environment card. */
export function compareByLastActivity(a, b) {
  const diff = lastOperationMs(b) - lastOperationMs(a);
  if (diff) return diff;
  return naturalNameCompare(a.name, b.name);
}

/**
 * GitLab-style page list: 1 2 3 4 5 … 289, with a window around the current page.
 */
export function pageWindow(current, total) {
  if (total <= 0) return [];
  if (total <= 8) return Array.from({ length: total }, (_, i) => i + 1);
  const cur = Math.min(Math.max(1, current), total);
  const pages = new Set([1, total, cur]);
  for (let i = cur - 2; i <= cur + 2; i++) {
    if (i >= 1 && i <= total) pages.add(i);
  }
  if (cur <= 4) {
    for (let i = 1; i <= Math.min(5, total); i++) pages.add(i);
  }
  if (cur >= total - 3) {
    for (let i = Math.max(1, total - 4); i <= total; i++) pages.add(i);
  }
  const sorted = [...pages].sort((a, b) => a - b);
  const items = [];
  let prev = 0;
  for (const page of sorted) {
    if (prev && page - prev > 1) items.push("…");
    items.push(page);
    prev = page;
  }
  return items;
}
