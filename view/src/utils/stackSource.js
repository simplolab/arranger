import { ARRANGER_GITLAB_REPO, gitlabBlobHref } from "./gitlabRef.js";

export const ARRANGER_TF_CONF_PATH = "src/arranger_cdktn/registry.py";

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
 * Stack source, in the same shape as a service's Arranger rows. `stack` is
 * the catalog source file. The registry selects implementations by name.
 */
export function stackSourceRows(stack, sha) {
  if (!stack) return [];
  const ref = sha || "main";
  const rows = [];
  if (stack.source_file) rows.push(row("stack", "stack", [fileLink(stack.source_file, ref)]));
  rows.push(row("registry", "registry", [fileLink(ARRANGER_TF_CONF_PATH, ref)]));
  return rows;
}
