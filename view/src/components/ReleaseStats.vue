<template>
  <div class="space-y-6">
    <p v-if="store.errors.delivery" class="card px-5 py-4 text-sm text-red-700">
      {{ store.errors.delivery }}
    </p>
    <p v-else-if="!store.delivery && store.loading.stats" class="card px-5 py-4" role="status">
      <LoadingValue loading />
    </p>
    <p v-else-if="!store.delivery" class="card px-5 py-4 text-sm text-slate-500">
      This API does not report release versions yet.
    </p>

    <template v-else>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div v-for="tile in tiles" :key="tile.label" class="card px-4 py-3">
          <div class="text-[10px] uppercase tracking-wider text-slate-400">{{ tile.label }}</div>
          <div class="mt-1 text-2xl font-semibold tabular-nums" :class="tile.tone">{{ typeof tile.value === "number" ? formatCount(tile.value) : tile.value }}</div>
          <div class="text-[11px] text-slate-400">{{ tile.hint }}</div>
        </div>
      </div>

      <section class="card px-5 py-5">
        <h2 class="text-sm font-semibold text-slate-800">Release versions per day <InfoTip class="ml-1">Successful image builds whose tag is a release semver. The colour is how far the number moved from the previous release of that image. A rebuild of the same number is counted above and left off the chart.</InfoTip></h2>
        <div class="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500">
          <span v-for="series in bumpSeries" :key="series.key" class="inline-flex items-center gap-1.5">
            <span class="h-2 w-2 rounded-sm" :class="series.color" />
            {{ series.label }}
          </span>
        </div>
        <StackedBarChart class="mt-4" :points="bumpPoints" :series="bumpSeries" />
      </section>

      <section class="card px-5 py-5">
        <h2 class="text-sm font-semibold text-slate-800">Production applies and the test before them <InfoTip class="ml-1">Untested is a production apply with no test run before it. A successful production apply counts as tested when the last test run for that environment finished in the {{ lookback }} hours before it.</InfoTip></h2>
        <div class="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500">
          <span v-for="series in gateSeries" :key="series.key" class="inline-flex items-center gap-1.5">
            <span class="h-2 w-2 rounded-sm" :class="series.color" />
            {{ series.label }}
          </span>
        </div>
        <StackedBarChart class="mt-4" :points="gatePoints" :series="gateSeries" />
      </section>

      <section class="card px-5 py-5">
        <h2 class="text-sm font-semibold text-slate-800">Applies by layer <InfoTip class="ml-1">Versioned means the apply named a release semver in its image-tag override. Most production applies pin the tag in config, so they stay unversioned here.</InfoTip></h2>
        <table class="mt-3 w-full text-xs">
          <thead class="text-[10px] uppercase tracking-wider text-slate-400">
            <tr>
              <th class="py-1 text-left font-medium">Layer</th>
              <th class="py-1 text-right font-medium">Applies</th>
              <th class="py-1 text-right font-medium">Versioned</th>
              <th class="py-1 text-right font-medium">Tested</th>
              <th class="py-1 text-right font-medium">Test red</th>
              <th class="py-1 text-right font-medium">No test</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in deploys" :key="row.scope" class="border-t border-slate-100">
              <td class="py-1.5 font-medium text-slate-700">{{ row.scope }}</td>
              <td class="py-1.5 text-right tabular-nums text-slate-600">{{ formatCount(row.applies) }}</td>
              <td class="py-1.5 text-right tabular-nums text-slate-600">{{ formatCount(row.versioned) }}</td>
              <td class="py-1.5 text-right tabular-nums text-slate-600">{{ formatCount(row.tested) }}</td>
              <td class="py-1.5 text-right tabular-nums" :class="row.tested_red ? 'text-rose-700' : 'text-slate-400'">
                {{ row.tested_red }}
              </td>
              <td class="py-1.5 text-right tabular-nums" :class="row.untested ? 'text-amber-700' : 'text-slate-400'">
                {{ row.untested }}
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="card px-5 py-5">
        <h2 class="text-sm font-semibold text-slate-800">Recent release versions</h2>
        <table class="mt-3 w-full text-xs">
          <thead class="text-[10px] uppercase tracking-wider text-slate-400">
            <tr>
              <th class="py-1 text-left font-medium">Image</th>
              <th class="py-1 text-left font-medium">Version</th>
              <th class="py-1 text-left font-medium">Bump</th>
              <th class="py-1 text-right font-medium">When</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in recent" :key="`${row.image}-${row.version}-${row.occurred_at}`" class="border-t border-slate-100">
              <td class="py-1.5 font-medium text-slate-700">{{ row.image }}</td>
              <td class="py-1.5 tabular-nums text-slate-600">{{ row.version }}</td>
              <td class="py-1.5 text-slate-600">{{ row.bump }}</td>
              <td class="py-1.5 text-right text-slate-500" :title="formatTime(row.occurred_at)">
                {{ relativeTime(row.occurred_at) }}
              </td>
            </tr>
          </tbody>
        </table>
        <p v-if="!recent.length" class="py-6 text-center text-xs text-slate-400">
          No release semver was built in this window.
        </p>
      </section>
    </template>
  </div>
</template>

<script setup>
import InfoTip from "@/components/InfoTip.vue";
import { computed } from "vue";
import { useCatalogStore } from "@/stores/catalogStore";
import StackedBarChart from "@/components/StackedBarChart.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { formatTime, relativeTime } from "@/utils/format";
import { formatCount } from "@/utils/formatCount";

const store = useCatalogStore();

const bumpSeries = [
  { key: "patch", label: "patch", color: "bg-slate-400" },
  { key: "minor", label: "minor", color: "bg-blue-500" },
  { key: "major", label: "major", color: "bg-violet-500" },
  { key: "first", label: "first release", color: "bg-emerald-400" },
];

const gateSeries = [
  { key: "tested", label: "tested", color: "bg-emerald-500" },
  { key: "tested_red", label: "test failed", color: "bg-rose-500" },
  { key: "untested", label: "no test", color: "bg-amber-400" },
];

const report = computed(() => store.delivery);
const lookback = computed(() => report.value?.test_lookback_hours ?? 24);
const deploys = computed(() => report.value?.deploys || []);
const recent = computed(() => report.value?.recent || []);

const tiles = computed(() => {
  const versions = report.value?.versions || {};
  const released = (versions.major || 0) + (versions.minor || 0) + (versions.patch || 0) + (versions.first || 0);
  const production = deploys.value.find((row) => row.scope === "production") || {};
  const tests = report.value?.tests || {};
  return [
    {
      label: "Release versions",
      value: released,
      hint: `${versions.patch || 0} patch · ${versions.minor || 0} minor · ${versions.major || 0} major`,
      tone: "text-slate-900",
    },
    {
      label: "Production applies",
      value: production.applies || 0,
      hint: `${production.versioned || 0} named a release semver`,
      tone: "text-slate-900",
    },
    {
      label: "No test before prod",
      value: production.untested || 0,
      hint: `no test in the ${lookback.value}h before`,
      tone: production.untested ? "text-amber-700" : "text-slate-900",
    },
    {
      label: "Test runs",
      value: (tests.succeeded || 0) + (tests.failed || 0),
      hint: `${tests.failed || 0} failed · ${report.value?.service_count ?? "—"} services in the catalog`,
      tone: tests.failed ? "text-rose-700" : "text-slate-900",
    },
  ];
});

function shortDay(day) {
  return String(day).slice(5);
}

const bumpPoints = computed(() =>
  (report.value?.days || []).map((day) => ({
    label: shortDay(day.day),
    values: day.bumps || {},
  }))
);

const gatePoints = computed(() =>
  (report.value?.days || []).map((day) => ({
    label: shortDay(day.day),
    values: day.deploys?.production || {},
  }))
);
</script>
