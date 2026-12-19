<template>
  <div
    role="group"
    :aria-label="label"
    class="inline-flex shrink-0 rounded-lg bg-slate-100 p-0.5 text-xs font-semibold"
  >
    <button
      v-for="option in options"
      :key="option.id"
      type="button"
      class="rounded-md px-3 py-1.5 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
      :class="modelValue === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
      :aria-pressed="modelValue === option.id"
      @click="$emit('update:modelValue', option.id)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<script setup>
import { OPS_DAYS_OPTIONS } from "@/utils/opsDays";

defineProps({
  modelValue: { type: [Number, String], default: null },
  options: { type: Array, default: () => OPS_DAYS_OPTIONS },
  label: { type: String, default: "Time window" },
});

defineEmits(["update:modelValue"]);
</script>
