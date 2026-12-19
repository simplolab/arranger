<template>
  <span>
    <span class="text-[10px] uppercase tracking-wider text-slate-400">task id</span>
    {{ " " }}
    <span class="break-all font-mono text-slate-700">{{ taskId }}</span>
    <RouterLink
      :to="taskPageTo(taskId)"
      class="ml-1 inline-flex h-5 w-5 shrink-0 translate-y-0.5 items-center justify-center rounded border border-slate-200 bg-slate-100 text-slate-500 hover:bg-slate-200 hover:text-slate-800"
      title="Open this task on its page"
      aria-label="Open this task on its page"
      @click.stop
    >
      <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
        <path d="M6.5 13.5 13.5 6.5" stroke-linecap="round" />
        <path d="M8 6.5h5.5V12" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    </RouterLink>
  </span>
</template>

<script setup>
import { RouterLink } from "vue-router";
import { taskPageTo } from "@/utils/taskPage";

defineProps({
  taskId: { type: String, required: true },
});
</script>
