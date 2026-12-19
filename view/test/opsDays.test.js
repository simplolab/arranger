import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DEFAULT_OPS_DAYS, OPS_DAYS_OPTIONS, calendarWindowStart, emptyOpsText, keepPageWindow, opsDaysParam, parseOpsDays, parseWindowDays, withDays } from "../src/utils/opsDays.js";

test("home windows are operations chips", () => {
  for (const days of [1, 7, 30, 90]) {
    assert.equal(parseOpsDays(String(days)), days);
    assert.ok(OPS_DAYS_OPTIONS.some((option) => option.id === days));
  }
});

test("every operations window opens on today; only Statistics opens on 30 days", () => {
  assert.equal(DEFAULT_OPS_DAYS, 1);
  for (const junk of [undefined, "", "abc", "0", "-3", "1.5", []]) assert.equal(parseOpsDays(junk), 1);
  assert.equal(opsDaysParam(undefined), "1");
  assert.equal(parseOpsDays("all"), "all");
  const root = new URL("../src/", import.meta.url);
  assert.match(readFileSync(new URL("views/StatsView.vue", root), "utf8"), /parseWindowDays\(route\.query\.days, WINDOWS, 30\)/);
  assert.match(readFileSync(new URL("stores/catalogStore.js", root), "utf8"), /statsDays: 30,/);
  assert.match(readFileSync(new URL("stores/catalogStore.js", root), "utf8"), /opsDaysFilter: DEFAULT_OPS_DAYS,/);
});

test("clicking around a page keeps its window", () => {
  const env = { name: "environment", params: { envName: "b" } };
  const onEnv = (days) => ({ name: "environment", query: days === undefined ? {} : { days } });
  assert.deepEqual(keepPageWindow(env, onEnv("7")).query, { days: "7" });
  assert.deepEqual(keepPageWindow(env, onEnv(["all", "7"])).query, { days: "all" });
  assert.deepEqual(keepPageWindow(env, onEnv("junk")).query, { days: "1" });
  assert.equal(keepPageWindow(env, onEnv(undefined)), env, "no window in the address, no window on the link");
  assert.equal(keepPageWindow(env, { name: "stats", query: { days: "7" } }), env, "Statistics has its own window");
  assert.equal(keepPageWindow(env, { name: "operations", query: { days: "7" } }), env);
});

test("the Operations tiles all open the list in the window they were counted in", () => {
  const tiles = readFileSync(new URL("../src/components/RecentOperations.vue", import.meta.url), "utf8");
  assert.doesNotMatch(tiles, /days: "all"|=== "all" \? 90/, "a tile must not jump to another window");
  assert.equal((tiles.match(/store\.pulseDays/g) || []).length >= 6, true);
});

test("the service Builds card has its own 30-day feed, whatever window the list is on", () => {
  const root = new URL("../src/", import.meta.url);
  const store = readFileSync(new URL("stores/catalogStore.js", root), "utf8");
  assert.match(store, /const SERVICE_BUILDS_DAYS = 30;/);
  assert.match(store, /kind: "build",[\s\S]{0,80}days: String\(SERVICE_BUILDS_DAYS\)/);
  assert.match(readFileSync(new URL("views/ServiceView.vue", root), "utf8"), /store\.serviceBuilds\.filter\(isBuildOperation\)/);
});

test("an empty feed names the window the chips are using", () => {
  assert.equal(emptyOpsText(30), "Nothing in the last 30 days");
  assert.equal(emptyOpsText(1), "Nothing today");
  assert.equal(emptyOpsText(1, { filtered: true }), "Nothing matches this filter today");
  assert.equal(emptyOpsText(7, { filtered: true }), "Nothing matches this filter in the last 7 days");
  assert.equal(emptyOpsText("all"), "No operations recorded");
  assert.equal(emptyOpsText("all", { filtered: true }), "Nothing matches this filter");
  assert.equal(
    emptyOpsText("all", { allTimeEmpty: "No operations recorded for this environment" }),
    "No operations recorded for this environment"
  );
});

test("a day window starts at local midnight, not 24 hours ago", () => {
  const now = new Date(2026, 10, 19, 18, 40);
  assert.equal(calendarWindowStart(1, now), new Date(2026, 10, 19, 0, 0).getTime());
  assert.equal(calendarWindowStart(7, now), new Date(2026, 10, 13, 0, 0).getTime());
  const lastEvening = new Date(2026, 10, 18, 20, 0).getTime();
  assert.ok(lastEvening < calendarWindowStart(1, now));
});

const WINDOW_CASES = [
  ["D1 a listed value wins", "7", [7, 30, 90], 30, 7],
  ["D1 an unlisted number falls back", "1", [7, 30, 90], 30, 30],
  ["D1 junk falls back", "7abc", [7, 30, 90], 30, 30],
  ["D1 empty falls back", "", [7, 30, 90], 30, 30],
  ["D1 absent falls back", undefined, [1, 7, 30, 90], 1, 1],
  ["D1 the first of a repeated parameter is read", ["90", "7"], [7, 30, 90], 30, 90],
];
for (const [name, value, allowed, fallback, expected] of WINDOW_CASES) {
  test(name, () => assert.equal(parseWindowDays(value, allowed, fallback), expected));
}

test("D1 withDays adds the window and keeps the rest of the link", () => {
  const to = { name: "operations", query: { environment: "preview1", op: "x" } };
  assert.deepEqual(withDays(to, 7), { name: "operations", query: { environment: "preview1", op: "x", days: "7" } });
  assert.deepEqual(withDays({ name: "environment", params: { envName: "a" } }, 30), {
    name: "environment",
    params: { envName: "a" },
    query: { days: "30" },
  });
  assert.deepEqual(withDays({ name: "x", query: { days: "1" } }, 7).query, { days: "1" }, "an explicit days stays");
  assert.deepEqual(withDays(to, "all").query.days, "all");
  assert.equal(to.query.days, undefined, "the input is not mutated");
});

test("D2 no window-less link to an environment is left in the stats and findings components", () => {
  const root = new URL("../src/", import.meta.url);
  for (const rel of [
    "components/ActivityStats.vue",
    "components/StandsStats.vue",
    "components/StillFailingCard.vue",
  ]) {
    const text = readFileSync(new URL(rel, root), "utf8");
    assert.match(text, /withDays\(/, `${rel} never calls withDays`);
    assert.doesNotMatch(text, /:to="\{\s*name: 'environment'/, `${rel} has a link to an environment without days`);
  }
  const still = readFileSync(new URL("components/StillFailingCard.vue", root), "utf8");
  assert.ok((still.match(/withDays\(/g) || []).length >= 3, "StillFailingCard: env x2 and the tests link");
  const env = readFileSync(new URL("views/EnvironmentView.vue", root), "utf8");
  assert.match(env, /useCardOperation\(route, store, pagedOperations\)/, "FAILED stays on the stand with its window");
  const cardTo = readFileSync(new URL("utils/cardStatus.js", root), "utf8");
  assert.match(cardTo, /const query = \{ \.\.\.route\.query, op: operationId \}/);
});

test("D3 Stats and audit write their choice to the address", () => {
  const root = new URL("../src/views/", import.meta.url);
  for (const [rel, needle] of [
    ["StatsView.vue", /route\.query\.days/],
    ["AuditView.vue", /query\.status = status/],
  ]) {
    assert.match(readFileSync(new URL(rel, root), "utf8"), needle, rel);
  }
});
