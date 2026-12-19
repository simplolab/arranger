const source = globalThis.__ARRANGER_VIEW__ || {};

export const ARRANGER_GITLAB_REPO = {
  gitlab_url: source.arrangerRepo || "https://github.com/simplolab/arranger",
};

export const DEVOPS_ANSIBLE_GITLAB_REPO = {
  gitlab_url: source.ansibleRepo || null,
};

export const ARRANGER_SERVICE_LISTS_PATH = "src/arranger_cdk8s/registry.py";
export const ARRANGER_ENV_SERVICES_PATH = source.projectPath || "";

export const SECRETS_SOPS_REPO = {
  gitlab_url: source.secretsRepo || null,
};

const TENANT_FILE_NAME = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;

/**
 * GitLab blob for that tenant's encrypted secrets file, or empty. At the commit
 * the last apply read when that is a git sha, otherwise on main.
 */
export function tenantSecretsHref(tenant, sha = "") {
  const name = String(tenant || "").trim();
  if (!TENANT_FILE_NAME.test(name)) return "";
  const ref = isGitShaTag(String(sha || "").trim()) ? String(sha).trim() : "main";
  return gitlabBlobHref(SECRETS_SOPS_REPO, ref, `secrets/${name}.enc.yaml`);
}

export function isSemverTag(tag) {
  return /^v?\d+\.\d+/.test(tag);
}

export function isGitShaTag(tag) {
  return /^[0-9a-f]{7,40}$/i.test(tag);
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

export function cleanImageTags(tags) {
  if (!Array.isArray(tags)) return [];
  return uniqueInOrder(tags.map((tag) => String(tag).trim()).filter(Boolean));
}

/** Short or full git sha among image tags, or null. */
export function imageGitSha(tags) {
  return cleanImageTags(tags).find((tag) => isGitShaTag(tag)) || null;
}

/** Browsable GitLab URL: repos may carry an ssh:// clone address. */
export function gitlabHref(repo) {
  const url = repo?.gitlab_url || "";
  if (/^https?:\/\//i.test(url)) return url.replace(/\.git$/, "");
  const match = url.match(/^ssh:\/\/git@([^:/]+)(?::\d+)?\/(.+?)(?:\.git)?$/);
  if (match) return `https://${match[1]}/${match[2]}`;
  return null;
}

function revisionBase(base) {
  return base.startsWith("https://github.com/") ? base : `${base}/-`;
}

/** File tree at a commit, tag, or branch, or empty. */
export function gitlabTreeHref(repo, ref) {
  const base = (gitlabHref(repo) || "").replace(/\/$/, "");
  const value = String(ref || "").trim();
  if (!base || !value) return "";
  return `${revisionBase(base)}/tree/${encodeURIComponent(value)}`;
}

/** GitLab page of one commit, or empty. Only a real git sha opens a page. */
export function gitlabCommitHref(repo, sha) {
  const base = (gitlabHref(repo) || "").replace(/\/$/, "");
  const value = String(sha || "").trim();
  if (!base || !isGitShaTag(value)) return "";
  return `${revisionBase(base)}/commit/${value}`;
}

/** One file in that tree, or empty. `..` is not a path we will open. */
export function gitlabBlobHref(repo, ref, path) {
  const base = (gitlabHref(repo) || "").replace(/\/$/, "");
  const value = String(ref || "").trim();
  const file = String(path || "").trim().replace(/^\/+/, "");
  if (!base || !value || !file || file.split("/").includes("..")) return "";
  const encoded = file
    .split("/")
    .map((part) => encodeURIComponent(part))
    .join("/");
  return `${revisionBase(base)}/blob/${encodeURIComponent(value)}/${encoded}`;
}

/**
 * One catalog `repo_urls` entry, as a repo the GitLab helpers understand.
 * Several URLs stay unresolved: the list does not say which image is which.
 */
export function gitlabRepoFromUrls(urls) {
  const list = (Array.isArray(urls) ? urls : []).filter(Boolean);
  if (list.length !== 1) return null;
  return { gitlab_url: list[0] };
}

/** Repo that built this service's image, else the first repo with a GitLab URL. */
export function gitlabRepoForService(repos, serviceName) {
  const rows = Array.isArray(repos) ? repos : [];
  const named = rows.find((row) => row.image?.image_name === serviceName && gitlabHref(row));
  if (named) return named;
  const catalogImage = rows.find((row) => row.image?.image_name && gitlabHref(row));
  if (catalogImage) return catalogImage;
  return rows.find((row) => gitlabHref(row)) || null;
}

/**
 * GitLab tree for an image tag on a stand. Prefers the sha the image carries
 * (the running commit). A version tag is used only when there is no sha.
 * Env-name and `latest` pills are not links.
 */
export function gitlabHrefForImageTag(repo, tag, allTags) {
  const sha = imageGitSha(allTags);
  const ref = sha || (isSemverTag(tag) ? String(tag).trim() : "");
  return gitlabTreeHref(repo, ref);
}

/**
 * Hover text for a pill that opens GitLab at a tag or sha. The pill shows a short
 * alias, so the text says which commit it really is: the sha the image carries
 * when there is one (that is where the link goes), else the tag itself.
 */
export function gitlabAtTitle(tag, allTags) {
  const ref = imageGitSha(allTags) || String(tag || "").trim();
  return ref ? `Source at ${ref}` : undefined;
}

/** Path after the GitLab host, for a compact link label. */
export function gitlabRepoLabel(url) {
  const href = gitlabHref({ gitlab_url: url || "" }) || url || "";
  try {
    return decodeURIComponent(new URL(href).pathname.replace(/^\//, "").replace(/\.git$/, ""));
  } catch {
    return url || "";
  }
}

/** List-row links from `repo_urls` on `GET /api/v1/services`. */
export function gitlabRepoLinks(urls) {
  return (urls || []).map((url) => ({
    href: gitlabHref({ gitlab_url: url }),
    label: gitlabRepoLabel(url),
  }));
}
