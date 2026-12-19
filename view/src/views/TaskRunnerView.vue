<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <header>
        <h1 class="text-heading-md">{{ LABELS.taskRunner }}</h1>
        <p class="text-caption mt-1">
          Read-only live state from the ARRANGER task control plane. This is
          transient execution history, not the permanent CLI audit.
        </p>
      </header>

      <p
        v-for="message in monitorErrors"
        :key="message"
        class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ message }}
      </p>
      <p
        v-if="store.errors.linkedTask"
        class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ store.errors.linkedTask }}
      </p>

      <section class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <div class="card px-4 py-4">
          <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Control plane</p>
          <div class="mt-2 flex items-center gap-2">
            <StatusDot
              :status="healthReady ? 'ok' : 'failed'"
              :title="healthReady ? 'API, queue, and Dragonfly are ready' : 'Readiness failed'"
            />
            <span class="text-sm font-semibold text-slate-800">
              {{ healthReady ? "ready" : "unavailable" }}
            </span>
          </div>
        </div>
        <div class="card px-4 py-4">
          <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">API</p>
          <p class="mt-2 text-sm font-semibold text-slate-800">
            {{ store.controlPlaneHealth?.liveness ? "live" : "unknown" }}
          </p>
        </div>
        <div class="card px-4 py-4">
          <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Arranger source</p>
          <p
            class="mt-2 font-mono text-sm font-semibold text-slate-800"
            :title="store.controlPlaneHealth?.source_revision || ''"
          >
            {{ sourceSha }}
          </p>
        </div>
        <div class="card px-4 py-4">
          <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Retained for</p>
          <p class="mt-2 text-sm font-semibold text-slate-800">{{ retention }}</p>
        </div>
      </section>

      <section class="card p-5">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 class="text-heading-md">Terraform drift schedule</h2>
            <p class="text-caption mt-0.5">Fleet scan · main · no parameters · overlap forbidden</p>
          </div>
        </div>

        <p v-if="store.loading.taskSchedules" class="mt-4" role="status"><LoadingValue loading /></p>
        <p v-else-if="!store.taskSchedules.length" class="mt-4 text-sm text-slate-400">No drift schedule configured</p>
        <ul v-else class="mt-4 divide-y divide-slate-100 border-t border-slate-100">
          <li v-for="schedule in store.taskSchedules" :key="schedule.id" class="flex flex-wrap items-center gap-3 py-3 text-sm">
            <div class="min-w-[15rem] flex-1">
              <p class="font-semibold text-slate-800">{{ schedule.name }}</p>
              <p class="mt-0.5 font-mono text-xs text-slate-500">{{ schedule.cron }} · {{ schedule.timezone }}</p>
              <p class="mt-0.5 text-xs text-slate-400">
                {{ scheduleStatusLabel(schedule, formatTime) }}
              </p>
            </div>
          </li>
        </ul>
      </section>

      <div class="card flex flex-wrap items-center gap-3 px-5 py-4">
        <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
          <button
            v-for="option in STATUS_OPTIONS"
            :key="option.value"
            class="rounded-md px-3 py-1.5 transition"
            :class="
              store.taskStatusFilter === option.value
                ? 'bg-blue-100 text-blue-800'
                : 'text-slate-500 hover:bg-slate-200'
            "
            @click="applyStatus(option.value)"
          >
            {{ option.label }}
          </button>
        </div>
        <span class="ml-auto text-xs text-slate-400">
          <LoadingValue v-if="store.loading.taskRunner && !store.taskPageFrom" loading />
          <template v-else>{{ rangeLabel }}</template>
        </span>
      </div>

      <OperatorTaskList
        title="Operator tasks"
        subtitle="Newest first · read-only"
        :loading="store.loading.taskRunner"
        :tasks="displayedRows"
        :empty-text="store.errors.taskRunnerTasks ? '' : 'No retained tasks match this filter'"
        :highlight-id="store.linkedTask?.id || ''"
      />

      <OpsPager :page="store.taskPageNumber" :page-count="store.taskPageCount" @go="goToPage" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import LoadingValue from "@/components/LoadingValue.vue";
import OperatorTaskList from "@/components/OperatorTaskList.vue";
import OpsPager from "@/components/OpsPager.vue";
import StatusDot from "@/components/StatusDot.vue";
import { formatTime, shortGitRef } from "@/utils/format";
import { LABELS } from "@/utils/labels";
import {
  activeTaskStatuses,
  retentionLabel,
  scheduleStatusLabel,
  withLinkedTask,
} from "@/utils/taskRunner";

const STATUS_OPTIONS = [
  { label: "All", value: "all" },
  { label: "Active", value: activeTaskStatuses() },
  { label: "Succeeded", value: "succeeded" },
  { label: "Failed", value: "failed,timed_out" },
];

const store = useCatalogStore();
const route = useRoute();
const linkedId = computed(() => queryValue(route.query.task));
const displayedRows = computed(() => withLinkedTask(store.taskPage, store.linkedTask));
const monitorErrors = computed(() =>
  [
    ...new Set(
      [store.errors.taskRunnerHealth, store.errors.taskRunnerTasks, store.errors.taskSchedules].filter(Boolean)
    ),
  ]
);

const healthReady = computed(
  () =>
    store.controlPlaneHealth?.status === "ready" &&
    store.controlPlaneHealth?.liveness &&
    store.controlPlaneHealth?.readiness
);
const sourceSha = computed(() => {
  const sha = store.controlPlaneHealth?.source_revision;
  return sha ? shortGitRef(sha) : "unknown";
});
const retention = computed(() =>
  retentionLabel(store.controlPlaneHealth?.retention_seconds)
);
const rangeLabel = computed(() => {
  if (!store.taskPageFrom) return "0 shown";
  const span = `${store.taskPageFrom}–${store.taskPageTo}`;
  return store.taskTotal !== null ? `${span} of ${store.taskTotal}` : span;
});

function queryValue(value) {
  if (Array.isArray(value)) return value[0] || "";
  return typeof value === "string" ? value : "";
}

function applyStatus(status) {
  store.setTaskFilters({ status });
  store.loadTaskMonitor();
}

function goToPage(page) {
  store.setTaskOffset((page - 1) * store.taskPageSize);
  store.loadTaskMonitor();
}

watch(
  linkedId,
  (id) => {
    store.loadLinkedTask(id || null);
  },
  { immediate: true }
);

onMounted(() => {
  store.loadTaskMonitor();
  store.loadTaskSchedules();
});
</script>
