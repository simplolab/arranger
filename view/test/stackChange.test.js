import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { anyStackRunning, staleStackLamp } from "../src/utils/stackChange.js";
import { liveFeeds } from "../src/utils/liveFeeds.js";

const NOW = Date.parse("2026-12-16T17:00:00Z");
const minutesAgo = (m) => new Date(NOW - m * 60_000).toISOString();
const run = (id, status, extra = {}) => ({
  operation_id: id,
  status,
  event_type: "terraform.apply.started",
  action: "apply",
  started_at: minutesAgo(3),
  occurred_at: minutesAgo(3),
  ...extra,
});
const stack = (tenant, last) => ({ id: "aws-vpc", last_by_tenant: { [tenant]: last } });

test("a stack with a deploy running in any tenant is running", () => {
  const stacks = [stack("example", { last_mutating_operation: run("op-1", "running") })];
  assert.equal(anyStackRunning(stacks, NOW), true);
});

test("finished, failed, stalled or absent runs are not running", () => {
  assert.equal(anyStackRunning([stack("d1", { last_mutating_operation: run("a", "succeeded") })], NOW), false);
  assert.equal(anyStackRunning([stack("d1", { last_mutating_operation: run("a", "failed") })], NOW), false);
  const stalled = run("a", "running", { started_at: minutesAgo(61), occurred_at: minutesAgo(61) });
  assert.equal(anyStackRunning([stack("d1", { last_mutating_operation: stalled })], NOW), false);
  assert.equal(anyStackRunning([stack("d1", null)], NOW), false);
  assert.equal(anyStackRunning([], NOW), false);
  assert.equal(anyStackRunning(null, NOW), false);
});

test("the stack list is read on every poll of every page while a stack runs, and only then", () => {
  const idle = liveFeeds("environments");
  assert.equal(idle.stacks, false);
  assert.equal(liveFeeds("environments", { stacksRunning: true }).stacks, true);
  assert.equal(liveFeeds("operations", { stacksRunning: true }).stacks, true);
  assert.equal(liveFeeds("stack", { stacksRunning: false }).stacks, true);
});

test("the lamp is stale when the run list already shows its run finished", () => {
  const s = stack("example", { last_mutating_operation: run("op-1", "running") });
  assert.equal(staleStackLamp(s, "example", [run("op-1", "succeeded")], NOW), true);
  assert.equal(staleStackLamp(s, "example", [run("op-1", "failed")], NOW), true);
});

test("the lamp is not stale while the run is still running, or not in the list, or in another tenant", () => {
  const s = stack("example", { last_mutating_operation: run("op-1", "running") });
  assert.equal(staleStackLamp(s, "example", [run("op-1", "running")], NOW), false);
  assert.equal(staleStackLamp(s, "example", [run("op-9", "succeeded")], NOW), false);
  assert.equal(staleStackLamp(s, "example", [], NOW), false);
  assert.equal(staleStackLamp(s, "other", [run("op-1", "succeeded")], NOW), false);
  assert.equal(staleStackLamp(null, "example", null, NOW), false);
});

test("the poll reads the stack list again when the stack page's lamp is stale", () => {
  const layout = readFileSync(new URL("../src/layouts/MainLayout.vue", import.meta.url), "utf8");
  assert.match(layout, /staleStackLamp\(/);
  const store = readFileSync(new URL("../src/stores/catalogStore.js", import.meta.url), "utf8");
  assert.match(store, /anyStackRunning\(/);
  assert.match(store, /async refreshStacks\(/);
});
