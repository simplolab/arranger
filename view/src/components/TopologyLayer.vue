<template>
  <div class="card flex items-start justify-between gap-3 px-4 py-3">
    <div class="min-w-0">
      <p class="text-xs text-slate-500">{{ label }}</p>
      <RouterLink v-if="to" :to="to" class="block break-words font-semibold text-blue-700 hover:underline">{{ name }}</RouterLink>
      <p v-else class="break-words font-semibold">{{ name }}</p>
      <p class="mt-1 text-xs text-slate-500">{{ detail }}</p>
    </div>
    <span
      class="mt-1 shrink-0 rounded-full px-2 py-1 text-xs font-medium"
      :class="state.ready ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'"
    >{{ state.ready ? 'Ready' : state.present ? 'Waiting' : 'Missing' }}</span>
  </div>
</template>

<script setup>
defineProps({
  label: { type: String, required: true },
  name: { type: String, required: true },
  detail: { type: String, required: true },
  state: { type: Object, required: true },
  to: { type: Object, default: null },
});
</script>
