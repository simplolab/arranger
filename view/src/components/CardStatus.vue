<template>
  <RouterLink
    v-if="to"
    :to="to"
    class="-mx-1 inline-flex items-center gap-1.5 rounded-md px-1 outline-none hover:bg-red-50 focus-visible:ring-2 focus-visible:ring-red-400"
    :title="title ? `${title}. Opens that operation below.` : 'Opens that operation below.'"
  >
    <StatusDot :status="status" />
    <span class="whitespace-nowrap text-[11px] font-semibold uppercase tracking-wide underline-offset-2 hover:underline" :class="tone">
      {{ cardStatusWord(status) }}
    </span>
    <span v-if="ago" class="whitespace-nowrap text-[11px] font-medium tabular-nums" :class="tone">
      {{ ago }}
    </span>
  </RouterLink>
  <span v-else class="inline-flex items-center gap-1.5" :title="title">
    <StatusDot :status="status" />
    <span class="whitespace-nowrap text-[11px] font-semibold uppercase tracking-wide" :class="tone">
      {{ cardStatusWord(status) }}
    </span>
    <span v-if="ago" class="whitespace-nowrap text-[11px] font-medium tabular-nums" :class="tone">
      {{ ago }}
    </span>
  </span>
</template>

<script setup>
import StatusDot from "@/components/StatusDot.vue";
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { cardStatusWord } from "@/utils/cardStatus";

const props = defineProps({
  status: { type: String, default: "idle" },
  ago: { type: String, default: "" },
  title: { type: String, default: "" },
  to: { type: Object, default: null },
});

const TONE = {
  ok: "text-emerald-700",
  running: "text-amber-700",
  failed: "text-red-700",
  idle: "text-slate-400",
};

const tone = computed(() => TONE[props.status] || TONE.idle);
</script>
