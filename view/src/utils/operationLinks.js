import { ansibleHostPageTo, ansibleInventoryPageTo } from "./ansibleInventory.js";
import { windowReaching } from "./cardStatus.js";
import { gitlabCommitHref, gitlabRepoFromUrls } from "./gitlabRef.js";
import { operationsByTo } from "./opsBy.js";
import { DEFAULT_OPS_DAYS } from "./opsDays.js";
import { stackPageTo } from "./stackPage.js";

/**
 * The services a journal row names, each with the card it opens. A name the
 * catalog does not know has `to: null` and stays plain text, so no link leads
 * to a card that is not there. `known` is the set of catalog service names.
 */
export function operationServiceLinks(names, known) {
  const catalog = known instanceof Set ? known : new Set();
  return (Array.isArray(names) ? names : []).map((name) => ({
    name,
    to: catalog.has(name) ? { name: "service", params: { serviceName: name } } : null,
  }));
}

/**
 * The stack page a terraform row's stack opens: that stack in that run's
 * tenant, since the same stack id in another tenant is another page. `null`
 * when the row has no tenant or no stack.
 */
export function operationStackLink(op) {
  const tenant = op?.payload?.tenant;
  const stack = op?.payload?.stack;
  return tenant && stack ? stackPageTo(tenant, stack) : null;
}

/**
 * Where a build's commit opens: that commit in the repo that built the image.
 * The catalog says which services list the image and which repos they have. A
 * service named like the image wins over services that only list it. With one
 * repo the commit links there; with several, only if exactly one repo is named
 * like the image. Empty when the repo is unknown or ambiguous, or the commit is
 * not a sha.
 */
export function buildCommitHref(op, services) {
  const image = op?.payload?.image;
  const sha = op?.payload?.commit_sha;
  if (!image || !sha) return "";
  const owners = imageOwners(image, services);
  const urls = [...new Set(owners.flatMap((row) => row?.repo_urls || []))];
  return gitlabCommitHref(gitlabRepoFromUrls(urls.length > 1 ? namedLike(urls, image) : urls), sha);
}

/** The repo urls whose last path segment is the image name, as `example/ui` builds `ui`. */
function namedLike(urls, image) {
  return urls.filter((url) => String(url).replace(/\.git$/, "").split("/").pop() === image);
}

/** The services that build an image: the one named like it, else those that list it. */
function imageOwners(image, services) {
  const rows = Array.isArray(services) ? services : [];
  const named = rows.filter((row) => row?.name === image);
  return named.length ? named : rows.filter((row) => (row?.image_names || []).includes(image));
}

/** The card of the service that builds the image of a row, or `null` when none or several do. */
export function operationImageService(op, services) {
  const image = op?.payload?.image;
  if (!image) return null;
  const owners = imageOwners(image, services);
  return owners.length === 1 ? { name: "service", params: { serviceName: owners[0].name } } : null;
}

/**
 * Where an ansible row's target opens: the node when the run was limited to one
 * node of a known inventory (named by its name or its address), else that
 * inventory. `null` for an inventory the catalog does not know and for a run on
 * a bare host, which has no page.
 */
export function operationAnsibleTargetLink(ansible, inventories) {
  if (!ansible) return null;
  const name = ansible.cluster || ansible.host_group || ansible.inventory;
  const inventory = (Array.isArray(inventories) ? inventories : []).find((row) => row?.name === name);
  if (!inventory) return null;
  const limit = typeof ansible.limit === "string" ? ansible.limit.trim() : "";
  const nodes = (inventory.hosts || []).filter((host) => limit && (host.name === limit || host.address === limit));
  return nodes.length === 1 ? ansibleHostPageTo(inventory.name, nodes[0].name) : ansibleInventoryPageTo(inventory.name);
}

/**
 * The journal on one name, in the smallest window that still holds this run,
 * so the run is in the list the click opens. `null` when the row has no name.
 */
export function operationByLink(name, occurredAt, now = new Date()) {
  if (!name || name === "unknown") return null;
  return operationsByTo(name, windowReaching(occurredAt, DEFAULT_OPS_DAYS, now));
}
