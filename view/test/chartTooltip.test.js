import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { columnTooltip, segmentTooltip } from "../src/utils/chartTooltip.js";

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");

const parts = [
  { key: "ok", label: "succeeded", value: 5 },
  { key: "bad", label: "failed", value: 2 },
  { key: "none", label: "running", value: 0 },
];

test("a column's tooltip sums up its day, leaving out empty series", () => {
  assert.equal(columnTooltip({ label: "Mon 14" }, parts), "Mon 14: succeeded 5, failed 2");
  assert.equal(columnTooltip({ label: "Tue 15" }, []), "Tue 15: nothing");
});

test("a day nobody scanned says so, with whatever was counted", () => {
  assert.equal(columnTooltip({ label: "Wed 16", scanned: false }, []), "Wed 16: no scan");
  assert.equal(columnTooltip({ label: "Wed 16", scanned: false }, parts), "Wed 16: no scan, succeeded 5, failed 2");
});

test("a segment's tooltip names the day and that one series only", () => {
  assert.equal(segmentTooltip({ label: "Mon 14" }, parts[1]), "Mon 14: failed 2");
  assert.equal(segmentTooltip({ label: "Wed 16", scanned: false }, parts[0]), "Wed 16: no scan, succeeded 5");
});

test("the bar chart highlights only the segment under the cursor, not the whole column, and each segment has its own tooltip", () => {
  const text = read("components/StackedBarChart.vue");
  assert.doesNotMatch(text, /hover:bg-slate-100/);
  assert.equal((text.match(/hover:opacity-60/g) || []).length, 2);
  assert.match(text, /:title="segment\.tooltip"/);
  assert.match(text, /:title="column\.tooltip"/);
  assert.match(text, /segmentTooltip\(/);
});
