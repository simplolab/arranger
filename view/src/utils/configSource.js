import { ARRANGER_GITLAB_REPO, ARRANGER_SERVICE_LISTS_PATH, gitlabBlobHref } from "./gitlabRef.js";

function baseName(file) {
  return String(file).split("/").pop();
}

function fileLink(file, ref) {
  return {
    text: baseName(file),
    title: file,
    href: gitlabBlobHref(ARRANGER_GITLAB_REPO, ref, file),
  };
}

function row(key, label, files) {
  return { key, label, files };
}

/**
 * Arranger files for this service. `manifest generator` is the module. On a stand,
 * `configuration` lists the cluster file first, then the environment class
 * file when that is a different file.
 * Links use the configured source repository at the catalog sync revision.
 */
export function arrangerSourceRows(service, envName, sha) {
  if (!service) return [];
  const ref = sha || "main";
  const rows = [];
  if (service.source_file) rows.push(row("cdk8s", "manifest generator", [fileLink(service.source_file, ref)]));
  rows.push(row("registry", "registry", [fileLink(ARRANGER_SERVICE_LISTS_PATH, ref)]));
  const config = envName ? service.config_sources?.[envName] : null;
  const environment = config?.environment || "";
  const serviceFile = config?.service || "";
  const files = [];
  if (serviceFile && serviceFile !== environment) files.push(fileLink(serviceFile, ref));
  if (environment) files.push(fileLink(environment, ref));
  if (files.length) rows.push(row("configuration", "configuration", files));
  return rows;
}
