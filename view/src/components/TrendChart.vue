<template>
  <div :class="compact ? '' : 'grid grid-cols-[auto_minmax(0,1fr)] gap-x-1'">
    <div
      v-if="!compact"
      class="flex h-40 flex-col justify-between py-2 text-right text-[9px] leading-none tabular-nums text-slate-400"
    >
      <span>{{ formatCount(bounds.max) }}</span>
      <span>{{ formatCount((bounds.max + bounds.min) / 2) }}</span>
      <span>{{ formatCount(bounds.min) }}</span>
    </div>
    <svg
      :viewBox="`0 0 ${WIDTH} ${HEIGHT}`"
      class="w-full"
      :class="compact ? 'h-14' : 'h-40 min-w-0'"
      preserveAspectRatio="none"
    >
      <line
        v-for="y in compact ? [0.5] : [0.25, 0.5, 0.75]"
        :key="y"
        :x1="0"
        :x2="WIDTH"
        :y1="HEIGHT * y"
        :y2="HEIGHT * y"
        stroke="currentColor"
        class="text-slate-200"
        stroke-width="1"
        vector-effect="non-scaling-stroke"
      />
      <g v-for="line in lines" :key="line.key">
        <polyline
          :points="line.path"
          fill="none"
          :stroke="line.stroke"
          stroke-width="2"
          stroke-linejoin="round"
          vector-effect="non-scaling-stroke"
        />
        <circle
          v-for="dot in line.dots"
          :key="`${line.key}-${dot.label}`"
          :cx="dot.x"
          :cy="dot.y"
          r="3"
          :fill="line.stroke"
          vector-effect="non-scaling-stroke"
        >
          <title>{{ dot.label }}: {{ dot.value }}</title>
        </circle>
      </g>
    </svg>
    <template v-if="!compact">
      <div />
      <div class="mt-2 flex justify-between text-[10px] text-slate-400">
        <span>{{ first }}</span>
        <span>{{ last }}</span>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { formatCount } from "@/utils/formatCount.js";

const WIDTH = 600;
const HEIGHT = 160;
const PADDING = 8;

const props = defineProps({
  /** `[{ label, values: { seriesKey: number | null } }]`, oldest first. */
  points: { type: Array, required: true },
  /** `[{ key, label, stroke }]`. */
  series: { type: Array, required: true },
  compact: { type: Boolean, default: false },
});

/** Counts sit far from zero, so the axis hugs the data instead of the origin. */
const bounds = computed(() => {
  const values = props.points.flatMap((point) =>
    props.series.map((s) => point.values[s.key]).filter((v) => typeof v === "number")
  );
  if (!values.length) return { min: 0, max: 1 };
  const min = Math.min(...values);
  const max = Math.max(...values);
  return min === max ? { min: min - 1, max: max + 1 } : { min, max };
});

function coordinates(index, value) {
  const span = props.points.length > 1 ? props.points.length - 1 : 1;
  const { min, max } = bounds.value;
  return {
    x: (index / span) * WIDTH,
    y: HEIGHT - PADDING - ((value - min) / (max - min)) * (HEIGHT - PADDING * 2),
  };
}

const lines = computed(() =>
  props.series.map((s) => {
    const dots = props.points
      .map((point, index) => ({ point, index }))
      .filter(({ point }) => typeof point.values[s.key] === "number")
      .map(({ point, index }) => {
        const value = point.values[s.key];
        return { ...coordinates(index, value), value, label: point.label };
      });
    return {
      ...s,
      dots,
      path: dots.map((dot) => `${dot.x},${dot.y}`).join(" "),
    };
  })
);

const first = computed(() => props.points[0]?.label || "");
const last = computed(() => props.points[props.points.length - 1]?.label || "");
</script>
