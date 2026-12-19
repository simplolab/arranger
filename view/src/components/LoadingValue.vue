<template>
  <span
    v-if="loading"
    class="inline-block h-[0.8em] w-[0.8em] animate-spin motion-reduce:[animation-duration:3s] rounded-full border-2 border-slate-300 border-t-transparent align-[-0.05em]"
    role="status"
    aria-label="Loading"
  />
  <span v-else-if="unavailable" class="text-slate-400">—</span>
  <template v-else><slot>{{ shown }}</slot></template>
</template>

<script setup>
import { computed } from "vue";
import { formatCount } from "@/utils/formatCount";

// A count that has not answered yet is not a zero. Unavailable is a dash.
const props = defineProps({
  loading: { type: Boolean, default: false },
  unavailable: { type: Boolean, default: false },
  value: { type: [String, Number], default: "" },
});

const shown = computed(() => (typeof props.value === "number" ? formatCount(props.value) : props.value));
</script>
