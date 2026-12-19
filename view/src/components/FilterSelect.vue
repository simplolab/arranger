<template>
  <div class="relative inline-grid shrink-0 text-xs font-semibold">
    <!-- Every option is laid out invisibly in one grid cell: the control is as wide as the longest one. -->
    <span class="invisible col-start-1 row-start-1 flex flex-col px-3 py-2 pr-8" aria-hidden="true">
      <span v-for="text in texts" :key="text" class="h-0 overflow-hidden whitespace-nowrap">{{ text }}</span>
    </span>
    <select
      :value="modelValue"
      :aria-label="label"
      class="col-start-1 row-start-1 w-full rounded-lg border border-slate-200 bg-white py-2 pl-3 pr-8 text-xs font-semibold text-slate-900 outline-none focus:ring-2 focus:ring-blue-500"
      @change="$emit('update:modelValue', $event.target.value)"
    >
      <option v-for="option in options" :key="option.value" :value="option.value">{{ option.label }}</option>
    </select>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  modelValue: { type: String, default: "" },
  /** `{ value, label }`: the whole list, so the width fits the longest even when the list is filtered later. */
  options: { type: Array, required: true },
  label: { type: String, required: true },
  /** Texts that may appear later (a longer list the control should already fit). */
  fitTo: { type: Array, default: () => [] },
});

defineEmits(["update:modelValue"]);

const texts = computed(() => [...new Set([...props.options.map((o) => o.label), ...props.fitTo])]);
</script>
