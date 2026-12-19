<template>
  <span
    class="rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800"
    :class="compact ? 'text-[10px]' : 'text-[11px]'"
    :title="title"
  >
    vacant
  </span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  compact: { type: Boolean, default: false },
  /** Idle days used for this environment: label `ttl`, or `VACANT_TTL_DAYS`. */
  days: { type: Number, required: true },
});

const title = computed(() => `No activity for more than ${props.days} days`);
</script>
