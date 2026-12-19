/** Catalog service_type values that are Jobs, not always-on apps. */
const JOB_SERVICE_TYPES = new Set(["bootstrap"]);

const JOB_SERVICE_NAMES = new Set(globalThis.__ARRANGER_VIEW__?.jobServiceNames || []);

export function isJobWorkload(serviceType, serviceName) {
  if (JOB_SERVICE_TYPES.has(serviceType)) return true;
  return Boolean(serviceName) && JOB_SERVICE_NAMES.has(serviceName);
}
