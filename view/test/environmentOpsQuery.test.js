import test from "node:test";
import assert from "node:assert/strict";
import { journalScopeHasReadOnly, sidebarStackQuery, stackScopeChoice, stackScopeParam } from "../src/utils/opsFilters.js";
import {
  environmentFeedKind,
  environmentOpsSearch,
  operationsKindParam,
} from "../src/utils/environmentOpsQuery.js";

test("a stack feed splits all, mutating, and non-mutating", () => {
  assert.equal(stackScopeParam("all"), "");
  assert.equal(stackScopeParam("mutating"), "mutating");
  assert.equal(stackScopeParam("readonly"), "diff");
  assert.equal(stackScopeChoice(""), "all");
  assert.equal(stackScopeChoice("mutating"), "mutating");
  assert.equal(stackScopeChoice("diff"), "readonly");
  assert.equal(journalScopeHasReadOnly("all"), true);
  assert.equal(journalScopeHasReadOnly("k8s"), true);
  assert.equal(journalScopeHasReadOnly("terraform"), true);
  assert.equal(journalScopeHasReadOnly("ansible"), true);
  assert.equal(journalScopeHasReadOnly("k8s,build"), true);
  assert.equal(journalScopeHasReadOnly("build"), false);
  assert.equal(journalScopeHasReadOnly("test,manual"), false);
  const journal = readFileSync(new URL("../src/views/OperationsView.vue", import.meta.url), "utf8");
  assert.doesNotMatch(journal, /v-if="journalScopeVisible/);
  assert.match(journal, /v-if="!journalScopeHasReadOnly\(store\.opsKindFilter\)"/);
  assert.deepEqual(sidebarStackQuery("example", "vpc-stack"), {
    tenant: "example",
    kind: "terraform",
    stack: "vpc-stack",
    scope: "mutating",
  });
});

test("all types asks the feed for the stand window without terraform", () => {
  const params = new URLSearchParams(
    environmentOpsSearch({ touching: "preview60", days: "all", kind: "all", limit: 15, offset: 0 })
  );
  assert.equal(params.get("touching"), "preview60");
  assert.equal(params.get("days"), "all");
  assert.equal(params.get("limit"), "15");
  assert.equal(params.get("offset"), "0");
  assert.equal(params.get("kind"), "deployment,manual,test,tool");
  assert.equal(environmentFeedKind("terraform"), "k8s,manual,test,tool");
  assert.equal(environmentFeedKind("build"), "k8s,manual,test,tool");
  assert.equal(environmentFeedKind("k8s,terraform"), "k8s");
});

test("the tests chip is the event family, and k8s is deployment", () => {
  assert.equal(operationsKindParam("test"), "test");
  assert.equal(operationsKindParam("k8s,test"), "deployment,test");
  const params = new URLSearchParams(
    environmentOpsSearch({
      touching: "preview60",
      days: 30,
      kind: "k8s,test",
      limit: 15,
      offset: 15,
      tz: "America/Argentina/Buenos_Aires",
    })
  );
  assert.equal(params.get("kind"), "deployment,test");
  assert.equal(params.get("status"), null);
  assert.equal(params.get("days"), "30");
  const failed = new URLSearchParams(
    environmentOpsSearch({
      touching: "preview60",
      days: 1,
      kind: "all",
      status: "failed,running",
      limit: 15,
      offset: 0,
    })
  );
  assert.equal(failed.get("status"), "failed,running");
  assert.equal(params.get("tz"), "America/Argentina/Buenos_Aires");
  assert.equal(params.get("offset"), "15");
});

import { readFileSync } from "node:fs";
import { kindBesideEnvironment } from "../src/utils/environmentOpsQuery.js";

test("the changed chips are remembered and sent with the feed", () => {
  const store = readFileSync(new URL("../src/stores/catalogStore.js", import.meta.url), "utf8");
  assert.match(store, /opsChangedFilter: ""/);
  assert.match(store, /this\.opsChangedFilter = parseOpsChangedFilter\(changed\)/);
  assert.match(store, /query\.set\("changed", this\.opsChangedFilter\)/);
});

test("an environment filter drops the terraform chip and keeps the other kinds", () => {
  assert.equal(kindBesideEnvironment("terraform", "preview11"), "all");
  assert.equal(kindBesideEnvironment("k8s,terraform", "preview11"), "k8s");
  assert.equal(kindBesideEnvironment("k8s", "preview11"), "k8s");
  assert.equal(kindBesideEnvironment("all", "preview11"), "all");
  assert.equal(kindBesideEnvironment("terraform", ""), "terraform");
});

test("a stand filter and a service filter leave terraform out", () => {
  const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");
  const format = read("utils/format.js");
  assert.match(format, /if \(operationKind\(op\) === "terraform"\) \{\s*if \(environment\) return false;/);
  assert.equal(format.match(/if \(operationKind\(op\) === "terraform"\) return false;/g).length, 2);
});

test("F2 markup: tag count is clickable above the row link, and a stand filter hides terraform", () => {
  const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");
  const row = read("components/DeployedServiceRow.vue");
  assert.match(row, /<button[^>]*aria-label="[^"]*tag/s, "+N is not a control");
  assert.match(row, /relative z-10|pointer-events-auto/);
  assert.match(read("components/EnvSidebar.vue"), /stackApply\(stack, row\.tenant\)\.failed/);
  assert.match(read("components/EnvSidebar.vue"), /standStatusText\(standStatus\(env\)\)/);
  assert.match(read("views/StackView.vue"), /<CardStatus\s+:status="stackMoment\.status"/);
  const journal = read("views/OperationsView.vue");
  assert.doesNotMatch(journal, /terraformTenantNote/);
  assert.match(journal, /option\.id !== "terraform" \|\| !store\.opsEnvFilter/);
});

test("the Tools chip filters the journal and the environment feed", () => {
  assert.equal(operationsKindParam("tool"), "tool");
  assert.equal(operationsKindParam("k8s,tool"), "deployment,tool");
  assert.equal(environmentFeedKind("tool"), "tool");
});
