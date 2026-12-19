/**
 * Source rows for a service page. Every row is the same shape: the GitLab
 * repository that builds the image, when that repository is known, and the
 * image name under it.
 *
 * A runtime image already printed on one of this service's repos is not
 * repeated. An image from another catalog repo uses that repo. An image with
 * no single catalog repo is the name only.
 *
 * `owner` is the catalog service whose config lists that repository, and only
 * when that service is not the one on the page.
 *
 * @returns {{ key: string, repo: object | null, image: string, owner: string | null }[]}
 */
export function sourceRows(service, envName) {
  if (!service?.name || !service.class_name) return [];
  const repos = Array.isArray(service.repos) ? service.repos : [];
  const rows = repos.map((repo) => sourceRow(service.name, repo.repo_name || repo.gitlab_url || "repo", repo, repo.image?.image_name || ""));
  const imageName = runtimeImageName(service, envName);
  if (!imageName || rows.some((row) => row.image === imageName)) return rows;
  const repo = borrowedRepo(service, envName, imageName);
  rows.push(sourceRow(service.name, `image:${imageName}`, repo, imageName));
  return rows;
}

function sourceRow(serviceName, key, repo, image) {
  const owner = repo?.service_name;
  return {
    key,
    repo,
    image,
    owner: owner && owner !== serviceName ? owner : null,
  };
}

/** The catalog lists `namespace` as a service. It creates a namespace and ships no image. */
export function isNamespaceService(service) {
  return service?.name === "namespace";
}

/**
 * Image names of a service as the page knows them: what the catalog says this
 * stand runs, then the image of every repository that builds it. Unique, in
 * that order. Tags live on the stand's snapshot and are not tied to one image.
 * `namespace` is not an image, so its own name is not used as one.
 * A service with no repository image and no runtime image is the same:
 * the service name is not an image, and the block stays empty.
 */
export function serviceImageNames(service, envName) {
  if (!service?.name || isNamespaceService(service)) return [];
  const names = [];
  const add = (name) => {
    if (typeof name === "string" && name && !names.includes(name)) names.push(name);
  };
  if (envName) add(runtimeImageName(service, envName));
  for (const row of sourceRows(service, envName)) add(row.image);
  return names;
}

function runtimeImageName(service, envName) {
  const images = service.runtime_images || {};
  if (envName) return images[envName] || "";
  const values = [...new Set(Object.values(images).filter(Boolean))];
  if (values.length === 1) return values[0];
  return "";
}

function borrowedRepo(service, envName, imageName) {
  const map = service.runtime_image_repos || {};
  if (envName) {
    const repo = map[envName];
    return repo?.image_name === imageName ? repo : null;
  }
  const matches = Object.values(map).filter((repo) => repo?.image_name === imageName);
  const keys = new Set(matches.map((repo) => `${repo.gitlab_project || ""}/${repo.repo_name || ""}`));
  return keys.size === 1 ? matches[0] : null;
}
