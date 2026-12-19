<template>
  <button
    type="button"
    class="shrink-0 rounded-md px-1.5 py-0.5 text-[11px] font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-700 disabled:text-slate-400 disabled:hover:bg-transparent disabled:hover:text-slate-400"
    :disabled="disabled"
    @click="emit('collapse')"
  >
    {{ LABELS.collapseAll }}
  </button>
</template>

<script setup>
import { LABELS } from "@/utils/labels";

defineProps({
  disabled: { type: Boolean, required: true },
});

const emit = defineEmits(["collapse"]);
</script>
