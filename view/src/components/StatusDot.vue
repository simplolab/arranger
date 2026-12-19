<template>
  <span class="inline-flex items-center gap-1.5" :title="title">
    <span class="h-2.5 w-2.5 shrink-0 rounded-full" :class="dotClass" />
    <span v-if="withLabel" class="whitespace-nowrap text-[11px] font-semibold uppercase tracking-wide" :class="textClass">
      {{ label }}
    </span>
  </span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  status: { type: String, default: "idle" },
  withLabel: { type: Boolean, default: false },
  title: { type: String, default: "" },
  text: { type: String, default: "" },
});

const LABELS = {
  ok: "ok",
  running: "running",
  failed: "failed",
  idle: "no ops",
};

const DOTS = {
  ok: "bg-emerald-500",
  running: "bg-amber-500 motion-safe:animate-pulse",
  failed: "bg-red-500",
  idle: "bg-slate-300",
};

const TEXTS = {
  ok: "text-emerald-700",
  running: "text-amber-700",
  failed: "text-red-700",
  idle: "text-slate-400",
};

const label = computed(() => props.text || LABELS[props.status] || props.status);
const dotClass = computed(() => DOTS[props.status] || DOTS.idle);
const textClass = computed(() => TEXTS[props.status] || TEXTS.idle);
</script>
