<template>
  <div
    class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold"
    role="group"
    aria-label="Which outcomes to list"
  >
    <button
      v-for="option in OPS_STATUS_OPTIONS"
      :key="option.id"
      type="button"
      class="rounded-md px-3 py-1.5 transition"
      :class="isOpsFilterSelected(modelValue, option.id) ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
      :aria-pressed="isOpsFilterSelected(modelValue, option.id)"
      @click="$emit('update:modelValue', toggleOpsStatus(modelValue, option.id))"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<script setup>
import {
  OPS_STATUS_OPTIONS,
  isOpsFilterSelected,
  toggleOpsStatus,
} from "@/utils/opsFilters";

defineProps({
  modelValue: { type: String, default: "all" },
});

defineEmits(["update:modelValue"]);
</script>
