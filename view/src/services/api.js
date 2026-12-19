/**
 * Read-only contract served by arranger-view-api.
 */
export const API_ENDPOINTS = {
  health: "/api/v1/health",
  syncMeta: "/api/v1/catalog/syncs/latest",
  tenants: "/api/v1/tenants",
  tenant: (name) => `/api/v1/tenants/${encodeURIComponent(name)}`,
  environments: "/api/v1/environments",
  environment: (name) => `/api/v1/environments/${encodeURIComponent(name)}`,
  environmentK8sState: (name) =>
    `/api/v1/environments/${encodeURIComponent(name)}/k8s-state`,
  k8sStateIndexes: "/api/v1/k8s-state",
  k8sStates: "/api/v1/k8s-states",
  services: "/api/v1/services",
  service: (name) => `/api/v1/services/${encodeURIComponent(name)}`,
  serviceRepos: (name) => `/api/v1/services/${encodeURIComponent(name)}/repos`,
  operations: "/api/v1/operations",
  operation: (id) => `/api/v1/operations/${encodeURIComponent(id)}`,
  taskInvocations: "/api/v1/task-invocations",
  taskInvocation: (id) => `/api/v1/task-invocations/${encodeURIComponent(id)}`,
  trace: (id) => `/api/v1/traces/${encodeURIComponent(id)}`,
  controlPlaneHealth: "/api/v1/control-plane/health",
  controlPlaneTasks: "/api/v1/control-plane/tasks",
  controlPlaneTask: (id) => `/api/v1/control-plane/tasks/${encodeURIComponent(id)}`,
  controlPlaneResult: (id) =>
    `/api/v1/control-plane/tasks/${encodeURIComponent(id)}/result`,
  controlPlaneSchedules: "/api/v1/control-plane/schedules",
  terraformStacks: "/api/v1/terraform/stacks",
  redServices: "/api/v1/findings/red-services",
  redTests: "/api/v1/findings/red-tests",
  terraformDriftRun: "/api/v1/terraform/drift-runs/latest",
  terraformDriftStacks: "/api/v1/terraform/drift-runs/latest/stacks",
  statsActivity: "/api/v1/stats/activity",
  statsQuality: "/api/v1/stats/quality",
  statsDelivery: "/api/v1/stats/delivery",
  statsInventory: "/api/v1/stats/inventory",
  statsDrift: "/api/v1/stats/drift",
  statsStands: "/api/v1/stats/stands",
  cephClusters: "/api/v1/ceph-clusters",
  users: "/api/v1/users",
  ansibleInventories: "/api/v1/ansible/inventories",
  secretKeys: "/api/v1/secret-keys",
};

export const client = {
  async get(endpoint) {
    const response = await fetch(endpoint, { headers: { Accept: "application/json" } });
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const error = new Error(errorData.detail || errorData.message || `HTTP ${response.status}`);
      error.status = response.status;
      error.data = errorData;
      throw error;
    }
    if (response.status === 204) return null;
    return response.json();
  },
};

/** List endpoints may return a bare array or `{ items, total }`. */
export function unwrapOperations(data) {
  if (Array.isArray(data)) {
    return { items: data, total: null };
  }
  if (data && Array.isArray(data.items)) {
    return {
      items: data.items,
      total: typeof data.total === "number" ? data.total : null,
    };
  }
  return { items: [], total: null };
}
