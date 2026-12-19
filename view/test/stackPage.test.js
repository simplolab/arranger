import test from "node:test";
import assert from "node:assert/strict";
import {
  parseStackPageScope,
  stackOperationsSearch,
  stackPageScopeQuery,
  stackPageTo,
} from "../src/utils/stackPage.js";

test("a stack page is one stack in one tenant", () => {
  assert.deepEqual(stackPageTo("example", "vpc-stack"), {
    name: "stack",
    params: { tenant: "example", stackId: "vpc-stack" },
  });
});

test("the stack page opens on deploys and destroys", () => {
  assert.equal(parseStackPageScope(undefined), "mutating");
  assert.equal(parseStackPageScope(""), "mutating");
  assert.equal(parseStackPageScope("nope"), "mutating");
  assert.equal(parseStackPageScope("all"), "all");
  assert.equal(parseStackPageScope("diff"), "diff");
  assert.equal(stackPageScopeQuery("mutating"), undefined);
  assert.equal(stackPageScopeQuery("all"), "all");
  assert.equal(stackPageScopeQuery("diff"), "diff");
});

test("stack operations ask for terraform in that tenant and stack", () => {
  const params = new URLSearchParams(
    stackOperationsSearch({
      tenant: "example",
      stack: "vpc-stack",
      days: 7,
      scope: "mutating",
      tz: "America/Argentina/Buenos_Aires",
    })
  );
  assert.equal(params.get("tenant"), "example");
  assert.equal(params.get("stack"), "vpc-stack");
  assert.equal(params.get("kind"), "terraform");
  assert.equal(params.get("scope"), "mutating");
  assert.equal(params.get("days"), "7");
  assert.equal(params.get("limit"), "1000");
  assert.equal(params.get("tz"), "America/Argentina/Buenos_Aires");
  assert.equal(params.get("status"), null);
  const failed = new URLSearchParams(
    stackOperationsSearch({ tenant: "example", stack: "vpc-stack", status: "failed" })
  );
  assert.equal(failed.get("status"), "failed");

  const all = new URLSearchParams(
    stackOperationsSearch({ tenant: "example", stack: "vpc-stack", scope: "all", days: "all" })
  );
  assert.equal(all.get("scope"), null);
  assert.equal(all.get("days"), "all");

  const diffs = new URLSearchParams(
    stackOperationsSearch({ tenant: "example", stack: "vpc-stack", scope: "diff" })
  );
  assert.equal(diffs.get("scope"), "diff");
  assert.equal(diffs.get("days"), "1", "no window asked means today");
});
