import { ARRANGER_GITLAB_REPO, gitlabCommitHref, isGitShaTag } from "./gitlabRef.js";

/**
 * Which Arranger code a run used, for the `arranger` chip of a journal row.
 * Reads the run's `execution`: `arranger_git_ref` is the commit the checkout
 * stood on, `arranger_git_branch` is git's name for it, `arranger_requested_ref`
 * is the ref the run asked for (`ARRANGER_GIT_REF`).
 *
 * A detached checkout (a rollback to a commit or a tag) makes git call the
 * branch `HEAD`, and a failed lookup stores `unknown Git ...`. Neither is a
 * name, so the requested ref names the run instead, unless it is only a commit.
 * `null` when the run recorded nothing usable.
 */
export function arrangerRun(execution) {
  const sha = String(execution?.arranger_git_ref || "").trim();
  const commit = isGitShaTag(sha) ? sha : "";
  const name = refName(execution?.arranger_git_branch) || refName(execution?.arranger_requested_ref);
  if (!commit && !name) return null;

  const short = commit.slice(0, 7);
  return {
    text: [name, short].filter(Boolean).join(" · "),
    href: gitlabCommitHref(ARRANGER_GITLAB_REPO, commit),
    title: commit ? `Arranger commit ${commit}` : "Commit not recorded",
  };
}

/** A branch or tag name, or "" for git's placeholders and for a bare commit id. */
function refName(value) {
  const name = String(value || "").trim();
  if (!name || name === "HEAD" || name.startsWith("unknown Git")) return "";
  return isGitShaTag(name) ? "" : name;
}
