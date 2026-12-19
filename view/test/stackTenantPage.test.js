import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stackTenantOperationsSearch, stackTenantPageTo } from "../src/utils/stackPage.js";
import { stackTenantStatusMoment } from "../src/utils/cardStatus.js";
import { liveFeeds } from "../src/utils/liveFeeds.js";
import { keepPageWindow } from "../src/utils/opsDays.js";

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");

test("a terraform tenant has its own page under its stacks", () => {
  assert.deepEqual(stackTenantPageTo("example"), { name: "tenant-stacks", params: { tenant: "example" } });
  const router = read("router/index.js");
  assert.match(router, /path: "tenant\/:tenant\/stacks",\s+name: "tenant-stacks"/);
  assert.match(router, /component: StackTenantView/);
});

test("the page asks for the tenant's deploys and destroys, without a stack", () => {
  const params = new URLSearchParams(stackTenantOperationsSearch({ tenant: "example", days: 7, tz: "UTC" }));
  assert.equal(params.get("tenant"), "example");
  assert.equal(params.get("kind"), "terraform");
  assert.equal(params.get("scope"), "mutating");
  assert.equal(params.get("days"), "7");
  assert.equal(params.has("stack"), false);
});

test("the tenant card rolls its stacks up: failed first, then running, then ok", () => {
  const op = (id, at, status = "success") => ({ operation_id: id, finished_at: at, status });
  const failed = stackTenantStatusMoment([
    { lamp: "ok", operation: op("a", "2026-01-03T00:00:00Z") },
    { lamp: "failed", operation: op("b", "2026-01-01T00:00:00Z", "failed") },
    { lamp: "failed", operation: op("c", "2026-01-02T00:00:00Z", "failed") },
  ]);
  assert.equal(failed.status, "failed");
  assert.equal(failed.operationId, "c");
  assert.equal(failed.iso, "2026-01-02T00:00:00Z");

  const ok = stackTenantStatusMoment([
    { lamp: "ok", operation: op("a", "2026-01-03T00:00:00Z") },
    { lamp: "ok", operation: op("b", "2026-01-05T00:00:00Z") },
  ]);
  assert.deepEqual(ok, { status: "ok", iso: "2026-01-05T00:00:00Z" });

  assert.deepEqual(stackTenantStatusMoment([]), { status: "idle", iso: "" });
});

test("the tenant page keeps the window and refreshes the stack feeds", () => {
  const to = keepPageWindow(stackTenantPageTo("example"), { name: "tenant-stacks", query: { days: "7" } });
  assert.equal(to.query.days, "7");
  assert.equal(liveFeeds("tenant-stacks").stacks, true);
  assert.equal(liveFeeds("tenant-stacks").drift, true);
});

test("a sidebar tenant row opens the page and a chevron folds its stacks", () => {
  const sidebar = read("components/EnvSidebar.vue");
  assert.match(sidebar, /:to="stackTenantTo\(row\.tenant\)"/);
  assert.match(sidebar, /sidebarRowId\(\['terraform', row\.tenant\]\)/);
  assert.match(sidebar, /isStackTenantActive\(row\.tenant\)/);
  assert.match(sidebar, /route\.name === "tenant-stacks"/);
  const layout = read("layouts/MainLayout.vue");
  assert.match(layout, /route\.name === "tenant-stacks"/);
  assert.match(layout, /store\.selectStackTenant\(/);
});

test("the tenant page lists stacks, addresses, and operations, and waits with a spinner", () => {
  const view = read("views/StackTenantView.vue");
  assert.match(view, /<PagePath :crumbs="/);
  assert.match(view, /<LoadingValue loading \/>/);
  assert.match(view, /tenantDirectoryLines/);
  assert.match(view, /<OperationList/);
  assert.doesNotMatch(view, /Loading…/);
});
