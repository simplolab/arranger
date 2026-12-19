<template>
  <div v-if="summary" class="rounded-lg border border-slate-200 bg-white px-3 py-2">
    <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
      <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
        CTRF · from the JSON we would store
      </p>
      <span class="text-[11px] text-slate-500">
        {{ formatCtrfDuration(summary.stop - summary.start) }}
      </span>
    </div>

    <div class="flex h-2 overflow-hidden rounded-full bg-slate-100">
      <span class="bg-emerald-500" :style="{ width: `${pct.passed}%` }" />
      <span class="bg-red-500" :style="{ width: `${pct.failed}%` }" />
      <span class="bg-slate-400" :style="{ width: `${pct.skipped}%` }" />
    </div>
    <p class="mt-1.5 flex flex-wrap gap-x-3 text-[11px] text-slate-600">
      <span><span class="font-medium text-emerald-700">{{ summary.passed }}</span> passed</span>
      <span>
        <span class="font-medium" :class="summary.failed ? 'text-red-700' : 'text-slate-400'">
          {{ summary.failed }}
        </span>
        failed
      </span>
      <span><span class="font-medium text-slate-500">{{ summary.skipped }}</span> skipped</span>
      <span class="text-slate-400">{{ summary.tests }} tests</span>
    </p>

    <ul v-if="failed.length" class="mt-3 space-y-2">
      <li
        v-for="test in failed"
        :key="test.name"
        class="rounded-md border border-red-100 bg-red-50 px-2 py-1.5"
      >
        <p class="font-mono text-[11px] text-red-900">{{ shortTestName(test.name) }}</p>
        <p class="mt-0.5 text-[11px] text-red-800">{{ test.message }}</p>
      </li>
    </ul>
    <p v-else class="mt-3 text-[11px] text-slate-500">No failed tests in this launch.</p>

    <p v-if="skipped.length" class="mt-2 text-[11px] text-slate-500">
      Skipped:
      <span class="font-mono">{{ skipped.map((t) => shortTestName(t.name)).join(" · ") }}</span>
    </p>

    <details class="mt-3">
      <summary class="cursor-pointer text-[10px] font-semibold uppercase tracking-wider text-slate-400">
        Raw CTRF JSON
      </summary>
      <pre
        class="custom-scrollbar mt-1 max-h-40 overflow-auto rounded bg-slate-900 p-2 text-[10px] text-slate-100"
      >{{ JSON.stringify(ctrf, null, 2) }}</pre>
    </details>
  </div>
</template>

<script setup>
import { computed } from "vue";
import {
  barPercents,
  ctrfSummary,
  ctrfTestsByStatus,
  formatCtrfDuration,
  shortTestName,
} from "@/utils/ctrf";

const props = defineProps({
  ctrf: { type: Object, required: true },
});

const summary = computed(() => ctrfSummary(props.ctrf));
const pct = computed(() => barPercents(summary.value));
const failed = computed(() => ctrfTestsByStatus(props.ctrf, "failed"));
const skipped = computed(() => ctrfTestsByStatus(props.ctrf, "skipped"));
</script>
