import { isJobWorkload } from "./jobWorkload.js";

/**
 * Sidebar mark for one deployed name.
 * A service is a cube. `namespace` creates a namespace and is a folder.
 * A job is a play mark, and that mark is not the folder.
 */
/** Services stay in the order given. `namespace` moves to the end, above the Jobs group. */
export function withNamespaceLast(rows) {
  const apps = [];
  const namespaces = [];
  for (const row of rows || []) {
    if (row?.service === "namespace") namespaces.push(row);
    else apps.push(row);
  }
  return apps.concat(namespaces);
}

export function sidebarServiceGlyph(serviceName, serviceType) {
  if (serviceName === "namespace") return "folder";
  if (isJobWorkload(serviceType, serviceName)) return "play";
  return "cube";
}
