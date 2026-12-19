import { cardOperationTo } from "./cardStatus.js";
import { SECRETS_SOPS_REPO, gitlabCommitHref, isGitShaTag } from "./gitlabRef.js";
import { stackApplyLabel } from "./sidebarServiceApply.js";
import { stackPageTo } from "./stackPage.js";

/** The terraform stack whose apply writes the tenant secrets the Catalog lists. */
export const SECRETS_STACK_ID = globalThis.__ARRANGER_VIEW__?.secretsStackId || "";

const TONE = { ok: "ok", failed: "failed", running: "running" };

/**
 * The link from a tenant's Secrets frame to that tenant's last apply of the
 * secrets stack. It reads `last_by_tenant[tenant]` of the stack list, so it is
 * this tenant's own run, never the stack's last run in another tenant.
 * `null` when the stack is unknown or the tenant is not one of its tenants.
 * `relative`, `absolute` and `lampOf` are the page's own time and lamp helpers
 * (`stackLamp` of format.js), so this text matches the stack list word for word.
 * `sha` is the secrets repository commit that run read, or null when it is not recorded.
 */
export function tenantSecretsStackRun(stacks, tenant, { relative, absolute, lampOf } = {}) {
  const stack = (Array.isArray(stacks) ? stacks : []).find((row) => row?.id === SECRETS_STACK_ID);
  if (!stack || !tenant || !(stack.deployed_in_tenants || []).includes(tenant)) return null;

  const stackTo = stackPageTo(tenant, SECRETS_STACK_ID);
  const operation = stack.last_by_tenant?.[tenant]?.last_mutating_operation || null;
  const lamp = lampOf(stack, tenant);
  const label = stackApplyLabel(operation, relative, absolute, lamp);
  if (!label.text) {
    return {
      to: stackTo,
      text: "no apply yet",
      title: "No deploy or destroy of the secrets stack in this tenant",
      tone: "idle",
      sha: null,
    };
  }
  const iso = operation.finished_at || operation.occurred_at;
  const to = cardOperationTo({ ...stackTo, query: {} }, operation.operation_id, iso) || stackTo;
  const sha = String(operation.secrets_git_sha || "").trim();
  return {
    to,
    text: `apply ${label.text}`,
    title: label.title,
    tone: TONE[lamp] || (label.failed ? "failed" : "ok"),
    sha: isGitShaTag(sha) ? sha : null,
  };
}

/**
 * The secrets repository commit a journal row's secrets-stack run read, for the
 * `secrets` chip: `{short, sha, href}`, or null when the row is another stack,
 * the run recorded no commit (still running, or an older run), or the value is
 * not a git sha.
 */
export function operationSecretsCommit(op) {
  const payload = op?.payload;
  if (!SECRETS_STACK_ID || payload?.stack !== SECRETS_STACK_ID) return null;
  const sha = String(payload.secrets_git_sha || "").trim();
  if (!isGitShaTag(sha)) return null;
  return { short: sha.slice(0, 7), sha, href: gitlabCommitHref(SECRETS_SOPS_REPO, sha) };
}
