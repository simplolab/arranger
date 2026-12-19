<template>
  <span
    v-if="slot"
    class="rounded-md px-2 py-0.5 text-[11px] font-medium"
    :class="slot.state === 'held' ? 'bg-amber-50 text-amber-800' : 'bg-slate-100 text-slate-500'"
    :title="slot.title"
  >
    {{ slot.text }}
  </span>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import { releaseSlot } from "@/utils/releaseSlot";

const props = defineProps({
  environment: { type: Object, default: null },
});

// The remaining time counts down between catalog polls.
const now = ref(Date.now());
let timer = null;
onMounted(() => {
  timer = window.setInterval(() => {
    now.value = Date.now();
  }, 60000);
});
onUnmounted(() => {
  if (timer) window.clearInterval(timer);
});

const slot = computed(() => releaseSlot(props.environment, now.value));
</script>
