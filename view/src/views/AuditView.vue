<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-heading-md">
            {{ LABELS.journal }}
            <InfoTip class="ml-1">
              Every recorded <code class="text-xs">inv</code> task in the chosen window, newest
              first. This is the CLI trail, not the operations feed. The command field stays
              inside that window. An operation row still shows
              <span class="font-medium">audit</span> when it carries the same invocation.
            </InfoTip>
          </h1>
        </div>
        <DaysWindow :model-value="store.auditDaysFilter" @update:model-value="applyDays" />
      </header>

      <JournalTabs active="runs" />

      <div class="card space-y-3 px-5 py-4">
        <div class="flex flex-wrap items-center gap-3">
          <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
            <button
              v-for="option in STATUS_OPTIONS"
              :key="option"
              class="rounded-md px-3 py-1.5 capitalize transition"
              :class="store.auditStatusFilter === option ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              @click="applyStatus(option)"
            >
              {{ option }}
            </button>
          </div>
          <span class="ml-auto text-xs text-slate-400">
            <LoadingValue v-if="store.loading.audit && !store.auditPageFrom" loading />
            <template v-else>{{ rangeLabel }}</template>
          </span>
        </div>
        <CommandFilter :model-value="store.auditCommandFilter" @update:model-value="applyCommand" />
      </div>

      <p v-if="store.errors.audit" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.audit }}
      </p>
      <p
        v-if="store.errors.auditInvocation"
        class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ store.errors.auditInvocation }}
      </p>

      <div class="card">
        <div class="border-b border-slate-100 px-5 py-4">
          <h3 class="text-heading-md">{{ listTitle }}</h3>
          <p class="text-caption mt-0.5">Newest first</p>
        </div>

        <p v-if="auditState === 'loading'" class="px-5 py-10 text-center" role="status">
          <LoadingValue loading />
        </p>
        <p v-else-if="auditState === 'empty'" class="px-5 py-10 text-center text-sm text-slate-400">
          {{ emptyText }}
        </p>

        <ul class="divide-y divide-slate-100">
          <li
            v-for="row in displayedRows"
            :key="row.invocation_id"
            class="px-5 py-3 transition hover:bg-slate-100"
            :class="row.invocation_id === focusedRowId ? 'bg-sky-50/80' : ''"
          >
            <button type="button" class="w-full cursor-pointer text-left" @click="toggle(row.invocation_id)">
              <div class="flex flex-wrap items-center gap-2">
                <StatusDot :status="statusDot(row.status)" />
                <span class="font-mono text-[13px] font-semibold text-slate-800">{{ row.task_name }}</span>
                <span class="text-xs text-slate-400">{{ relativeTime(row.finished_at) }}</span>
                <span v-if="formatDuration(row.duration_ms)" class="text-xs text-slate-400">
                  · took {{ formatDuration(row.duration_ms) }}
                </span>
              </div>
              <div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
                <span>
                  <span class="text-[10px] uppercase tracking-wider text-slate-400">by</span>
                  {{ " " }}
                  <span class="font-medium text-slate-700">{{ row.aws_caller || row.origin?.name || row.os_user || "unknown" }}</span>
                  <template v-if="row.ansible?.ci_user">
                    {{ " " }}<span class="text-slate-400">· CI</span>
                    {{ " " }}<span class="font-medium text-slate-700">{{ row.ansible.ci_user }}</span>
                  </template>
                </span>
                <template v-if="row.ansible">
                  <span v-if="ansibleTarget(row.ansible)">
                    <span class="text-[10px] uppercase tracking-wider text-slate-400">target</span>
                    {{ " " }}
                    <span class="font-medium text-slate-700">{{ ansibleTarget(row.ansible) }}</span>
                  </span>
                  <span v-if="row.ansible.playbook">
                    <span class="text-[10px] uppercase tracking-wider text-slate-400">playbook</span>
                    {{ " " }}
                    <span class="font-mono font-medium text-slate-700">{{ row.ansible.playbook }}</span>
                  </span>
                  <span
                    v-if="ansibleModeLabel(row.ansible.mode)"
                    class="rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide"
                    :class="row.ansible.mode === 'apply' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600'"
                  >
                    {{ ansibleModeLabel(row.ansible.mode) }}
                  </span>
                </template>
                <OperationIdLink
                  v-for="operationId in row.operation_ids || []"
                  :key="operationId"
                  :operation-id="operationId"
                />
                <span v-if="row.error" class="min-w-0 truncate text-rose-700">{{ row.error }}</span>
              </div>
            </button>

            <div v-if="openId === row.invocation_id" class="mt-3 rounded-lg bg-slate-50 px-3 py-3 text-xs text-slate-700">
              <dl class="grid gap-2 sm:grid-cols-[7rem_1fr]">
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Command</dt>
                <dd class="min-w-0 break-all font-mono">{{ row.cli_command || "—" }}</dd>
                <template v-if="row.tool">
                  <dt class="text-[10px] uppercase tracking-wider text-slate-400">Tool</dt>
                  <dd class="font-mono">{{ row.tool }}</dd>
                </template>
                <template v-if="row.aws_profile">
                  <dt class="text-[10px] uppercase tracking-wider text-slate-400">AWS profile</dt>
                  <dd>{{ row.aws_profile }}</dd>
                </template>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Started</dt>
                <dd>{{ formatTime(row.started_at) }}</dd>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Finished</dt>
                <dd>{{ formatTime(row.finished_at) }}</dd>
                <template v-for="item in ansibleDetails(row.ansible)" :key="item.label">
                  <dt class="text-[10px] uppercase tracking-wider text-slate-400">{{ item.label }}</dt>
                  <dd class="min-w-0 break-all" :class="item.mono ? 'font-mono' : ''">
                    <a
                      v-if="item.href"
                      :href="item.href"
                      :title="item.title"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="text-sky-700 underline-offset-2 hover:underline"
                    >
                      {{ item.value }}
                    </a>
                    <template v-else>{{ item.value }}</template>
                  </dd>
                </template>
                <template v-if="row.error">
                  <dt class="text-[10px] uppercase tracking-wider text-slate-400">Error</dt>
                  <dd class="text-rose-700">{{ row.error }}</dd>
                </template>
              </dl>
            </div>
          </li>
        </ul>
      </div>

      <OpsPager :page="store.auditPageNumber" :page-count="store.auditPageCount" @go="goToPage" />
    </div>
  </div>
</template>

<script setup>
import JournalTabs from "@/components/JournalTabs.vue";
import CommandFilter from "@/components/CommandFilter.vue";
import DaysWindow from "@/components/DaysWindow.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import InfoTip from "@/components/InfoTip.vue";
import { LABELS } from "@/utils/labels";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import OperationIdLink from "@/components/OperationIdLink.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { listState } from "@/utils/listState";
import OpsPager from "@/components/OpsPager.vue";
import StatusDot from "@/components/StatusDot.vue";
import { ansibleDetails, ansibleModeLabel, ansibleTarget } from "@/utils/ansibleRun";
import { formatDuration, formatTime, relativeTime, statusDot } from "@/utils/format";
import { emptyOpsText, parseOpsDays } from "@/utils/opsDays";

const STATUS_OPTIONS = ["all", "succeeded", "failed"];

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();
const openId = ref(null);

const focusedId = computed(() => queryValue(route.query.invocation));
const focusedRowId = computed(() => store.auditInvocation?.invocation_id || "");

const displayedRows = computed(() => {
  const focus = store.auditInvocation;
  const page = store.auditPage;
  if (!focus) return page;
  return [focus, ...page.filter((row) => row.invocation_id !== focus.invocation_id)];
});

const auditState = computed(() =>
  listState({ loading: store.loading.audit, count: displayedRows.value.length, error: store.errors.audit })
);

const emptyText = computed(() =>
  emptyOpsText(store.auditDaysFilter, {
    filtered: store.auditStatusFilter !== "all" || Boolean(store.auditCommandFilter),
    allTimeEmpty: "No tasks recorded",
  })
);

const listTitle = computed(() => {
  if (store.auditStatusFilter === "failed") return "Failed tasks";
  if (store.auditStatusFilter === "succeeded") return "Succeeded tasks";
  return "All tasks";
});

const rangeLabel = computed(() => {
  if (!store.auditPageFrom) return "0 shown";
  const span = `${store.auditPageFrom}–${store.auditPageTo}`;
  return store.auditTotal !== null ? `${span} of ${store.auditTotal}` : span;
});

function queryValue(value) {
  if (Array.isArray(value)) return value[0] || "";
  return typeof value === "string" ? value : "";
}

function applyStatus(status) {
  const query = { ...route.query };
  if (status === "all") delete query.status;
  else query.status = status;
  router.replace({ query });
}

function applyCommand(command) {
  if (command === store.auditCommandFilter) return;
  const query = { ...route.query };
  if (command) query.command = command;
  else delete query.command;
  router.replace({ query });
}

function applyDays(days) {
  const query = { ...route.query, days: String(days) };
  router.replace({ query });
}

function goToPage(page) {
  store.setAuditOffset((page - 1) * store.auditPageSize);
  store.loadAuditPage();
}

function toggle(id) {
  openId.value = openId.value === id ? null : id;
}

watch(
  () => [queryValue(route.query.status), queryValue(route.query.command), queryValue(route.query.days)],
  ([status, command, days]) => {
    if (!focusedId.value) openId.value = null;
    store.setAuditFilters({
      status: STATUS_OPTIONS.includes(status) ? status : "all",
      command: command.trim(),
      days: parseOpsDays(days),
    });
    store.loadAuditPage();
  },
  { immediate: true }
);

watch(
  focusedId,
  (id) => {
    store.loadAuditInvocation(id || null);
  },
  { immediate: true }
);

watch(
  () => store.auditInvocation?.invocation_id,
  (id) => {
    if (id) openId.value = id;
  }
);
</script>
