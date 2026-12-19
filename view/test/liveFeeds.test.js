import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { liveFeeds, refreshIntervalMs } from "../src/utils/liveFeeds.js";

const NONE = {
  pulse: false,
  drift: false,
  stacks: false,
  redServices: false,
  redTests: false,
  snapshots: false,
};

test("the operations journal polls every 10 seconds, other pages keep the shared interval", () => {
  assert.equal(refreshIntervalMs("operations", 30), 10_000);
  assert.equal(refreshIntervalMs("operations", 5), 5_000);
  assert.equal(refreshIntervalMs("audit", 30), 30_000);
  assert.equal(refreshIntervalMs("environment", 45), 45_000);
  const layout = readFileSync(new URL("../src/layouts/MainLayout.vue", import.meta.url), "utf8");
  assert.match(layout, /refreshIntervalMs\(route\.name, REFRESH_SECONDS\)/);
});

test("the operations page polls its tiles and nothing else", () => {
  assert.deepEqual(liveFeeds("operations"), { ...NONE, pulse: true });
});

test("findings polls drift, stacks and both red lists, but not the tiles", () => {
  assert.deepEqual(liveFeeds("findings"), {
    ...NONE,
    drift: true,
    stacks: true,
    redServices: true,
    redTests: true,
  });
});

test("an environment page polls the red services it marks", () => {
  assert.deepEqual(liveFeeds("environment"), { ...NONE, redServices: true });
});

test("a stack page polls the scan and the stack list it shows", () => {
  assert.deepEqual(liveFeeds("stack"), { ...NONE, drift: true, stacks: true });
});

test("pages that show none of the shared feeds poll none of them", () => {
  for (const page of [
    "environments",
    "catalog",
    "audit",
    "task-runner",
    "operator-task",
    "stats",
    "service",
    "service-in-env",
  ]) {
    assert.deepEqual(liveFeeds(page), NONE, page);
  }
});

test("the slow round refreshes the sidebar feeds but not tiles nobody sees", () => {
  assert.deepEqual(liveFeeds("stats", { slowDue: true }), {
    pulse: false,
    drift: true,
    stacks: true,
    redServices: true,
    redTests: true,
    snapshots: true,
  });
});

test("the Refresh button reads every feed", () => {
  assert.deepEqual(liveFeeds("audit", { force: true }), {
    pulse: true,
    drift: true,
    stacks: true,
    redServices: true,
    redTests: true,
    snapshots: true,
  });
});
