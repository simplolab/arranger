import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  STAND_CHANGE_REFRESH_MS,
  deployingServices,
  pendingServices,
  removingServices,
  runningStandChange,
  staleSnapshots,
  standRefreshEnvName,
} from "../src/utils/standChange.js";

const NOW = Date.parse("2026-12-16T11:00:00Z");
const minutesAgo = (m) => new Date(NOW - m * 60_000).toISOString();

const applyOp = (services, extra = {}) => ({
  status: "running",
  action: "apply",
  event_type: "deployment.started",
  occurred_at: minutesAgo(2),
  started_at: minutesAgo(2),
  services,
  ...extra,
});
const env = (name, op) => ({ name, last_operation: op, last_mutating_operation: op });

test("a running apply on a stand names its services as deploying", () => {
  const stand = env("example", applyOp(["arranger-view-api", "arranger-view"]));
  assert.deepEqual([...deployingServices(stand, NOW)].sort(), ["arranger-view", "arranger-view-api"]);
  assert.equal(runningStandChange(stand, NOW).action, "apply");
});

test("a finished, failed, or stalled run names nothing", () => {
  assert.equal(deployingServices(env("d1", applyOp(["a"], { status: "succeeded" })), NOW).size, 0);
  assert.equal(deployingServices(env("d1", applyOp(["a"], { status: "failed" })), NOW).size, 0);
  const stalled = applyOp(["a"], { started_at: minutesAgo(61), occurred_at: minutesAgo(61) });
  assert.equal(runningStandChange(env("d1", stalled), NOW), null);
  assert.equal(deployingServices(env("d1", stalled), NOW).size, 0);
});

test("a delete runs on the stand but does not mark services as deploying", () => {
  const del = applyOp(["a"], { action: "delete" });
  assert.notEqual(runningStandChange(env("d1", del), NOW), null);
  assert.equal(deployingServices(env("d1", del), NOW).size, 0);
});

test("a running delete names the services it is removing, and no apply marks them", () => {
  const del = applyOp(["arranger-view", "arranger-view-api"], { action: "delete" });
  assert.deepEqual([...removingServices(env("d1", del), NOW)].sort(), ["arranger-view", "arranger-view-api"]);
  assert.equal(deployingServices(env("d1", del), NOW).size, 0);
  assert.equal(removingServices(env("d1", applyOp(["a"])), NOW).size, 0);
});

test("a stalled or finished delete removes no highlight", () => {
  const stalled = applyOp(["a"], { action: "delete", started_at: minutesAgo(61), occurred_at: minutesAgo(61) });
  assert.equal(removingServices(env("d1", stalled), NOW).size, 0);
  assert.equal(removingServices(env("d1", applyOp(["a"], { action: "delete", status: "succeeded" })), NOW).size, 0);
});

test("a running op that is not a stand change (a test, a stack) is ignored", () => {
  const test_ = applyOp(["a"], { event_type: "test.started", action: "test" });
  assert.equal(runningStandChange(env("d1", test_), NOW), null);
  const stack = applyOp(["a"], { event_type: "terraform.started", action: "deploy" });
  assert.equal(runningStandChange(env("d1", stack), NOW), null);
});

test("no services recorded, or no environment, means nothing is marked", () => {
  assert.equal(deployingServices(env("d1", applyOp(undefined)), NOW).size, 0);
  assert.equal(deployingServices(env("d1", applyOp([])), NOW).size, 0);
  assert.equal(deployingServices(null, NOW).size, 0);
  assert.equal(runningStandChange({}, NOW), null);
});

test("the stand page refreshes its stand list while a stand change runs, nothing else", () => {
  const running = [env("example", applyOp(["a"]))];
  assert.equal(standRefreshEnvName("environment", "example", running, NOW), "example");
  assert.equal(standRefreshEnvName("environment", "develop2", running, NOW), null);
  assert.equal(standRefreshEnvName("operations", "example", running, NOW), null);
  const idle = [env("example", applyOp(["a"], { status: "succeeded" }))];
  assert.equal(standRefreshEnvName("environment", "example", idle, NOW), null);
  assert.equal(STAND_CHANGE_REFRESH_MS, 15_000);
});

const done = (id, at = "2026-12-16T10:59:00Z", status = "succeeded") =>
  env("d1", applyOp(["a"], { operation_id: id, status, finished_at: at }));
const running_ = (id) => env("d1", applyOp(["a"], { operation_id: id }));

test("a stand whose snapshot is in memory is re-read once its last apply changed", () => {
  const loaded = new Set(["d1"]);
  const first = staleSnapshots(new Map(), [done("op-1")], loaded, NOW);
  assert.deepEqual(first.reload, []);

  const same = staleSnapshots(first.signatures, [done("op-1")], loaded, NOW);
  assert.deepEqual(same.reload, []);

  const next = staleSnapshots(same.signatures, [done("op-2", "2026-12-16T11:00:00Z")], loaded, NOW);
  assert.deepEqual(next.reload, ["d1"]);

  const again = staleSnapshots(next.signatures, [done("op-2", "2026-12-16T11:00:00Z")], loaded, NOW);
  assert.deepEqual(again.reload, []);
});

test("an apply that runs is waited for, then read once when it ends", () => {
  const loaded = new Set(["d1"]);
  const base = staleSnapshots(new Map(), [done("op-1")], loaded, NOW);
  const during = staleSnapshots(base.signatures, [running_("op-2")], loaded, NOW);
  assert.deepEqual(during.reload, []);
  const still = staleSnapshots(during.signatures, [running_("op-2")], loaded, NOW);
  assert.deepEqual(still.reload, []);
  const ended = staleSnapshots(still.signatures, [done("op-2", "2026-12-16T11:00:00Z")], loaded, NOW);
  assert.deepEqual(ended.reload, ["d1"]);
});

test("an apply seen only while running is still read when it ends", () => {
  const loaded = new Set(["d1"]);
  const seen = staleSnapshots(new Map(), [running_("op-2")], loaded, NOW);
  assert.deepEqual(seen.reload, []);
  const ended = staleSnapshots(seen.signatures, [done("op-2")], loaded, NOW);
  assert.deepEqual(ended.reload, ["d1"]);
});

test("an apply that started and ended between two reads is not missed", () => {
  const loaded = new Set(["d1"]);
  const base = staleSnapshots(new Map(), [done("op-1")], loaded, NOW);
  const next = staleSnapshots(base.signatures, [done("op-2", "2026-12-16T11:00:00Z")], loaded, NOW);
  assert.deepEqual(next.reload, ["d1"]);
});

test("a stand with no snapshot in memory, or no stand change yet, is never re-read here", () => {
  const base = staleSnapshots(new Map(), [done("op-1")], new Set(["d1"]), NOW);
  const other = staleSnapshots(base.signatures, [done("op-2", "2026-12-16T11:00:00Z")], new Set(), NOW);
  assert.deepEqual(other.reload, []);
  const none = staleSnapshots(new Map(), [{ name: "d1" }], new Set(["d1"]), NOW);
  assert.deepEqual(none.reload, []);
  assert.deepEqual(staleSnapshots(null, null, null, NOW).reload, []);
});

test("a running apply lists the services the stand does not show yet, A to Z", () => {
  const stand = env("example", applyOp(["zeta", "arranger-view", "new-api"]));
  assert.deepEqual(pendingServices(stand, new Set(["arranger-view"]), NOW), ["new-api", "zeta"]);
});

test("nothing is pending when every service is listed, when no apply runs, or for a delete", () => {
  const stand = env("example", applyOp(["a", "b"]));
  assert.deepEqual(pendingServices(stand, new Set(["a", "b"]), NOW), []);
  assert.deepEqual(pendingServices(env("d1", applyOp(["a"], { status: "succeeded" })), new Set(), NOW), []);
  assert.deepEqual(pendingServices(env("d1", applyOp(["a"], { action: "delete" })), new Set(), NOW), []);
  assert.deepEqual(pendingServices(null, new Set(), NOW), []);
  assert.deepEqual(pendingServices(stand, null, NOW), ["a", "b"]);
});

test("the stand page shows pending services only once its list is loaded", () => {
  const page = readFileSync(new URL("../src/views/EnvironmentView.vue", import.meta.url), "utf8");
  assert.match(page, /pendingServices\(/);
  assert.match(page, /pendingRows/);
});

test("an all-services apply marks every service the stand lists, namespace included", () => {
  const stand = env("d1", applyOp(["all-services"]));
  const listed = ["namespace", "api", "web", "migrate-job"];
  assert.deepEqual([...deployingServices(stand, NOW, listed)].sort(), ["api", "migrate-job", "namespace", "web"]);
  assert.equal(deployingServices(stand, NOW).size, 0, "no list yet, nothing to mark");
});

test("an all-services delete marks every listed service but namespace, which a delete keeps", () => {
  const stand = env("d1", applyOp(["all-services"], { action: "delete" }));
  const listed = ["namespace", "api", "web"];
  assert.deepEqual([...removingServices(stand, NOW, listed)].sort(), ["api", "web"]);
});

test("a named namespace in a delete is still marked, and named services beside an alias stay", () => {
  const del = env("d1", applyOp(["namespace"], { action: "delete" }));
  assert.deepEqual([...removingServices(del, NOW, ["namespace", "api"])], ["namespace"]);
});

test("all-ui and all-core are subsets the page cannot name, so they mark nothing", () => {
  assert.equal(deployingServices(env("d1", applyOp(["all-ui"])), NOW, ["api", "web"]).size, 0);
  assert.equal(deployingServices(env("d1", applyOp(["all-core"])), NOW, ["api", "web"]).size, 0);
});

test("an alias is never a new service: no pending row is made of it", () => {
  const stand = env("d1", applyOp(["all-services"]));
  assert.deepEqual(pendingServices(stand, new Set(["api"]), NOW), []);
  const mixed = env("d1", applyOp(["all-ui", "brand-new"]));
  assert.deepEqual(pendingServices(mixed, new Set(), NOW), ["brand-new"]);
});

test("the sidebar and the stand page hand the stand's listed services to the marks", () => {
  const sidebar = readFileSync(new URL("../src/components/EnvSidebar.vue", import.meta.url), "utf8");
  assert.match(sidebar, /deployingServices\(env, Date\.now\(\), /);
  assert.match(sidebar, /removingServices\(env, Date\.now\(\), /);
  const page = readFileSync(new URL("../src/views/EnvironmentView.vue", import.meta.url), "utf8");
  assert.match(page, /deployingServices\([\s\S]*listedNames/);
});

test("the stand page marks its deploying services and reads the stand list on the timer", () => {
  const page = readFileSync(new URL("../src/views/EnvironmentView.vue", import.meta.url), "utf8");
  assert.match(page, /:deploying="deploying\.has\(service\.service\)"/);
  assert.match(page, /:removing="removing\.has\(service\.service\)"/);
  const row = readFileSync(new URL("../src/components/DeployedServiceRow.vue", import.meta.url), "utf8");
  assert.match(row, /motion-safe:animate-pulse/);
  assert.match(row, /line-through/);
  const sidebar = readFileSync(new URL("../src/components/EnvSidebar.vue", import.meta.url), "utf8");
  assert.equal((sidebar.match(/isDeploying\(env\.name, svc\.service\)/g) || []).length >= 2, true);
  assert.match(sidebar, /motion-safe:animate-pulse/);
  assert.match(sidebar, /isRemoving\(env\.name, svc\.service\)/);
  const layout = readFileSync(new URL("../src/layouts/MainLayout.vue", import.meta.url), "utf8");
  assert.match(layout, /standRefreshEnvName\(/);
  assert.match(layout, /STAND_CHANGE_REFRESH_MS/);
});
