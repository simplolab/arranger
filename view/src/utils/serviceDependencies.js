import { stackPageTo } from "./stackPage.js";

export function serviceDependencies(edges, service, environment, tenantFor) {
  return (edges || [])
    .filter((edge) => !environment || !edge.environment || edge.environment === environment)
    .map((edge) => {
      const envName = edge.environment || environment;
      const scope = environment ? null : envName;
      if (edge.relation_type === "requires_infra") {
        const tenant = envName && tenantFor(envName);
        const stack = edge.source === "arranger_dependency_checks" && edge.static_target;
        return {
          scope,
          label: "Requires " + edge.service_b,
          target: stack ? stack : null,
          to: stack && tenant ? stackPageTo(tenant, stack) : null,
        };
      }
      if (edge.relation_type === "depends_on") {
        const outgoing = edge.service_a === service;
        const serviceName = outgoing ? edge.service_b : edge.service_a;
        const to = envName
          ? { name: "service-in-env", params: { envName, serviceName } }
          : { name: "service", params: { serviceName } };
        return { scope, label: outgoing ? "Depends on" : "Used by", target: serviceName, to };
      }
      return { scope, label: edge.service_a + " → " + edge.service_b + " (" + edge.relation_type + ")" };
    });
}
