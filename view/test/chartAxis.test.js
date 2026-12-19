import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { chartAxis } from "../src/utils/chartAxis.js";

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");

test("the axis starts at zero and covers the tallest bar", () => {
  assert.deepEqual(chartAxis(3), { top: 3, ticks: [3, 2, 1, 0] });
  assert.deepEqual(chartAxis(7), { top: 8, ticks: [8, 6, 4, 2, 0] });
  assert.deepEqual(chartAxis(137), { top: 150, ticks: [150, 100, 50, 0] });
  assert.deepEqual(chartAxis(0), { top: 1, ticks: [1, 0] });
});

test("bar charts draw the tick numbers and scale bars to that top", () => {
  const text = read("components/StackedBarChart.vue");
  assert.match(text, /chartAxis\(max\.value\)/);
  assert.match(text, /formatCount\(tick\)/);
  assert.match(text, /yScale\.value\.top/);
  assert.match(text, /bottom: `calc\(\$\{column\.stackHeight\}% \+ 2px\)`/);
  assert.doesNotMatch(text, /total-\$\{column\.label\}/);
});

test("a compact sparkline draws no scale numbers beside the headline", () => {
  const text = read("components/TrendChart.vue");
  assert.match(text, /v-if="!compact"/);
  const labels = text.slice(text.indexOf('v-if="!compact"'), text.indexOf("<svg"));
  assert.match(labels, /formatCount\(bounds\.max\)/);
  assert.match(labels, /formatCount\(bounds\.min\)/);
});
