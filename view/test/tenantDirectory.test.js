import test from "node:test";
import assert from "node:assert/strict";
import { tenantDirectoryCards } from "../src/utils/tenantDirectory.js";

test("the directory lists active tenants even without networks or secrets", () => {
  const cards = tenantDirectoryCards([
    { name: "example", cluster_name: "arranger-local", tf_stacks: ["kind-cluster", "kubernetes-app"] },
    { name: "empty" },
    { name: "removed", is_active: false },
  ]);
  assert.deepEqual(cards.map((card) => card.name), ["empty", "example"]);
  assert.deepEqual(cards[1].lines.map((row) => row.value), ["arranger-local", "kind-cluster, kubernetes-app"]);
  assert.deepEqual(cards[1].secrets, []);
});
