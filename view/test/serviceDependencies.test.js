import assert from "node:assert/strict";
import test from "node:test";
import { serviceDependencies } from "../src/utils/serviceDependencies.js";

const service = { service_a: "board", service_b: "db", relation_type: "depends_on", environment: "preview" };
const infra = {
  service_a: "db", service_b: "operator", relation_type: "requires_infra",
  environment: "preview", source: "arranger_dependency_checks", static_target: "operators",
};

test("a service links only to its own environment and tenant", () => {
  const edges = [infra, service, { ...infra, environment: "review" }];
  const [stack, app, extra] = serviceDependencies(edges, "db", "preview", (env) => env === "preview" && "demo");
  assert.equal(extra, undefined);
  assert.deepEqual(stack.to, { name: "stack", params: { tenant: "demo", stackId: "operators" } });
  assert.equal(app.label, "Used by");
  assert.deepEqual(app.to, { name: "service-in-env", params: { envName: "preview", serviceName: "board" } });
});

test("global pages show the scope and never guess a stack or tenant", () => {
  const [dep] = serviceDependencies([service], "board", null);
  assert.equal(dep.scope, "preview");
  assert.equal(dep.to.params.serviceName, "db");
  assert.equal(serviceDependencies([infra], "db", null, () => undefined)[0].to, null);
  const external = { ...infra, source: "probe" };
  assert.equal(serviceDependencies([external], "db", null, () => "demo")[0].to, null);
});
