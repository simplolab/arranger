<template>
  <nav :aria-label="label" class="flex flex-wrap gap-1 border-b border-slate-200">
    <RouterLink
      v-for="item in tabs"
      :key="item.id"
      :to="item.to"
      class="-mb-px rounded-t-md border-b-2 px-3 py-2 text-xs font-semibold transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
      :class="item.id === active ? 'border-blue-600 text-slate-900' : 'border-transparent text-slate-500 hover:bg-slate-100 hover:text-slate-800'"
      :aria-current="item.id === active ? 'page' : undefined"
      :title="item.title"
    >
      {{ item.label }}
      <LoadingValue v-if="item.loading" class="ml-1" loading />
      <span v-else-if="item.count != null" class="ml-1 tabular-nums text-slate-400">{{ item.count }}</span>
    </RouterLink>
  </nav>
</template>

<script setup>
import { RouterLink } from "vue-router";
import LoadingValue from "@/components/LoadingValue.vue";

defineProps({
  /** `{ id, label, to, count?, title? }`; each tab is a real link. */
  tabs: { type: Array, required: true },
  active: { type: String, required: true },
  label: { type: String, default: "Sections" },
});
</script>
