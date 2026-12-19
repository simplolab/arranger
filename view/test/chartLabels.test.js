import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { axisLabelIndexes } from "../src/utils/chartLabels.js";

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");

test("a short window labels every day, the 7-day chart's dates all fit", () => {
  assert.deepEqual(axisLabelIndexes(7), [0, 1, 2, 3, 4, 5, 6]);
});

test("a 30-day window labels every fifth day and the last one", () => {
  assert.deepEqual(axisLabelIndexes(30), [0, 5, 10, 15, 20, 29]);
});

test("a 90-day window labels every fifteenth day and the last one", () => {
  assert.deepEqual(axisLabelIndexes(90), [0, 15, 30, 45, 60, 89]);
});

test("the first and the last day are always labelled, and labels never crowd", () => {
  for (const count of [2, 3, 5, 12, 31, 60, 365]) {
    const idx = axisLabelIndexes(count);
    assert.equal(idx[0], 0, `first of ${count}`);
    assert.equal(idx[idx.length - 1], count - 1, `last of ${count}`);
    assert.ok(idx.length <= 7, `at most 7 labels of ${count}`);
    // Up to 7 days every day is labelled; beyond that, labels are at least two days apart.
    if (count > 7) {
      for (let i = 1; i < idx.length; i++) {
        assert.ok(idx[i] - idx[i - 1] >= 2, `labels of ${count} too close at ${idx[i]}`);
      }
    }
  }
});

test("no days, or one day, label the way the chart needs", () => {
  assert.deepEqual(axisLabelIndexes(0), []);
  assert.deepEqual(axisLabelIndexes(1), [0]);
});

test("the bar chart labels the days under it at those positions, not just its two ends", () => {
  const text = read("components/StackedBarChart.vue");
  assert.match(text, /axisLabelIndexes\(props\.points\.length\)/);
  assert.match(text, /v-for="index in axisLabels"/);
  assert.doesNotMatch(text, /<span>\{\{ first \}\}<\/span>/);
});
