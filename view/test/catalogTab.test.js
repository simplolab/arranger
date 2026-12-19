import test from "node:test";
import assert from "node:assert/strict";
import { CATALOG_TABS, catalogTabQuery, parseCatalogTab } from "../src/utils/catalogTab.js";

const PARSE_CASES = [
  ["no query is Services", {}, "services"],
  ["a known rubric", { tab: "ceph" }, "ceph"],
  ["Stands is a rubric", { tab: "stands" }, "stands"],
  ["Versions is a rubric of its own", { tab: "versions" }, "versions"],
  ["Ansible is a rubric of its own", { tab: "ansible" }, "ansible"],
  ["junk falls back to Services", { tab: "nope" }, "services"],
  ["a tenant link lands on Tenants", { tenant: "example" }, "tenants"],
  ["an explicit tab beats the tenant guess", { tab: "stacks", tenant: "example" }, "stacks"],
  ["repeated tab takes the first", { tab: ["stacks", "ceph"] }, "stacks"],
];

for (const [name, query, expected] of PARSE_CASES) {
  test(`catalog tab: ${name}`, () => assert.equal(parseCatalogTab(query), expected));
}

test("Versions is the last rubric, the least used", () => {
  assert.equal(CATALOG_TABS.at(-1).id, "versions");
  assert.equal(CATALOG_TABS[0].id, "services");
  const stands = CATALOG_TABS.findIndex((tab) => tab.id === "stands");
  assert.ok(stands > CATALOG_TABS.findIndex((tab) => tab.id === "tenants"));
  assert.ok(stands < CATALOG_TABS.length - 1);
});

test("a rubric link drops the day window and keeps the tenant only for Tenants", () => {
  assert.deepEqual(catalogTabQuery({ days: "7", tenant: "example" }, "tenants"), {
    tab: "tenants",
    tenant: "example",
  });
  assert.deepEqual(catalogTabQuery({ days: "7", tenant: "example" }, "ceph"), { tab: "ceph" });
  assert.deepEqual(catalogTabQuery({ days: "7", tenant: "example" }, "stands"), { tab: "stands" });
  assert.deepEqual(catalogTabQuery({}, "stacks"), { tab: "stacks" });
});

test("the rubric that holds the secrets says so in its name", () => {
  const tenants = CATALOG_TABS.find((tab) => tab.id === "tenants");
  assert.match(tenants.label, /secrets/i);
});

test("k8s, terraform and ansible keep that order: Services, Stacks, Ansible", () => {
  const ids = CATALOG_TABS.map((tab) => tab.id);
  assert.deepEqual(ids.slice(0, 3), ["services", "stacks", "ansible"]);
  assert.equal(CATALOG_TABS[2].label, "Ansible");
});
