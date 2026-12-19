<template>
  <div class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-1.5">
    <div class="flex h-40 flex-col justify-between text-right text-[10px] leading-none tabular-nums text-slate-400">
      <span v-for="tick in yScale.ticks" :key="tick">{{ formatCount(tick) }}</span>
    </div>

    <div class="flex h-40 items-end gap-[3px]">
      <div
        v-for="column in columns"
        :key="column.label"
        class="group relative flex h-full flex-1 flex-col justify-end"
        :title="column.tooltip"
      >
        <span
          v-if="totals && column.total"
          class="pointer-events-none absolute inset-x-0 text-center text-[9px] leading-none tabular-nums text-slate-500"
          :style="{ bottom: `calc(${column.stackHeight}% + 2px)` }"
        >
          {{ formatCount(column.total) }}
        </span>
        <div v-if="grouped" class="flex h-full w-full items-end gap-px">
          <div v-if="!column.segments.length" class="h-px w-full bg-slate-200" />
          <div
            v-for="segment in column.segments"
            :key="segment.key"
            class="min-w-0 flex-1 rounded-t-sm"
            :class="segment.value ? `${segment.color} transition hover:opacity-60` : ''"
            :style="{ height: `${segment.height}%` }"
            :title="segment.value ? segment.tooltip : undefined"
          />
        </div>
        <template v-else>
          <div
            v-for="segment in column.segments"
            :key="segment.key"
            class="w-full transition first:rounded-t-sm hover:opacity-60"
            :class="segment.color"
            :style="{ height: `${segment.height}%` }"
            :title="segment.tooltip"
          />
          <div v-if="!column.segments.length" class="h-px w-full bg-slate-200" />
        </template>
      </div>
    </div>

    <div />
    <div>
      <div class="relative mt-2 h-3 text-[10px] leading-3 text-slate-400">
        <span
          v-for="index in axisLabels"
          :key="index"
          class="absolute whitespace-nowrap"
          :style="labelStyle(index)"
        >{{ points[index].label }}</span>
      </div>
      <slot />
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { chartAxis } from "@/utils/chartAxis.js";
import { columnTooltip, segmentTooltip } from "@/utils/chartTooltip.js";
import { axisLabelIndexes } from "@/utils/chartLabels.js";
import { formatCount } from "@/utils/formatCount.js";

const props = defineProps({
  /** `[{ label, values: { seriesKey: number } }]`, oldest first. */
  points: { type: Array, required: true },
  /** `[{ key, label, color }]` in stacking order, bottom first. */
  series: { type: Array, required: true },
  /** Print each day's total above its bar. */
  totals: { type: Boolean, default: false },
  /**
   * Side-by-side series instead of a stack. Use when the series overlap, so
   * adding their heights would invent a total nobody counted.
   */
  grouped: { type: Boolean, default: false },
});

const max = computed(() => {
  if (props.grouped) {
    const values = props.points.flatMap((point) =>
      props.series.map((s) => point.values[s.key] || 0)
    );
    return Math.max(1, ...values);
  }
  const totals = props.points.map((point) =>
    props.series.reduce((sum, s) => sum + (point.values[s.key] || 0), 0)
  );
  return Math.max(1, ...totals);
});

const yScale = computed(() => chartAxis(max.value));

const columns = computed(() =>
  props.points.map((point) => {
    const parts = props.series.map((s) => ({
      ...s,
      value: point.values[s.key] || 0,
    }));
    const present = parts.filter((part) => part.value > 0);
    const total = present.reduce((sum, part) => sum + part.value, 0);
    const forBars = props.grouped ? (present.length ? parts : []) : present.slice().reverse();
    const room = props.totals ? 0.9 : 1;
    return {
      label: point.label,
      total,
      stackHeight: (total / yScale.value.top) * 100 * room,
      tooltip: columnTooltip(point, parts),
      segments: forBars.map((part) => ({
        ...part,
        height: (part.value / yScale.value.top) * 100 * room,
        tooltip: segmentTooltip(point, part),
      })),
    };
  })
);

/** Which days get a date under the chart: the ends always, the rest spaced out. */
const axisLabels = computed(() => axisLabelIndexes(props.points.length));

/** The first label hangs off the left edge, the last off the right, the rest centre on their column. */
function labelStyle(index) {
  const count = props.points.length;
  if (index === 0) return { left: "0" };
  if (index === count - 1) return { right: "0" };
  return { left: `${((index + 0.5) / count) * 100}%`, transform: "translateX(-50%)" };
}
</script>
