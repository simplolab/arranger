<template>
  <div class="card">
    <div v-if="title || subtitle" class="border-b border-slate-100 px-5 py-4">
      <h3 v-if="title" class="text-heading-md">{{ title }}</h3>
      <p v-if="subtitle" class="text-caption" :class="title ? 'mt-0.5' : ''">{{ subtitle }}</p>
    </div>

    <p v-if="state === 'loading'" class="px-5 py-10 text-center" role="status">
      <LoadingValue loading />
    </p>
    <p v-else-if="state === 'empty' && emptyText" class="px-5 py-10 text-center text-sm text-slate-400">
      {{ emptyText }}
    </p>

    <ul class="divide-y divide-slate-100">
      <li
        v-for="row in tasks"
        :key="row.id"
        class="px-5 py-3 transition"
        :class="row.id === highlightId ? 'bg-sky-50/80' : 'hover:bg-slate-100'"
      >
        <div
          role="button"
          tabindex="0"
          class="cursor-pointer"
          :aria-expanded="openId === row.id"
          @click="toggle(row)"
          @keydown.enter.self.prevent="toggle(row)"
          @keydown.space.self.prevent
          @keyup.space.self.prevent="toggle(row)"
        >
          <div class="flex flex-wrap items-center gap-2">
            <StatusDot :status="taskStatusDot(row.status)" :title="statusLabel(row.status)" />
            <span class="action-pill action-other">{{ row.task }}</span>
            <span
              class="rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide"
              :class="statusClass(row.status)"
            >
              {{ statusLabel(row.status) }}
            </span>
            <span class="text-xs text-slate-400">{{ relativeTime(row.created_at) }}</span>
            <span v-if="duration(row)" class="text-xs text-slate-400">
              · {{ terminalTask(row.status) ? "took" : "for" }} {{ duration(row) }}
            </span>
          </div>
          <div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
            <span>
              <span class="text-[10px] uppercase tracking-wider text-slate-400">by</span>
              {{ " " }}
              <span class="font-medium text-slate-700">{{ row.actor }}</span>
            </span>
            <span>
              <span class="text-[10px] uppercase tracking-wider text-slate-400">source</span>
              {{ " " }}
              <span class="font-mono font-medium text-slate-700" :title="row.resolved_sha || undefined">
                {{ shortGitRef(row.resolved_sha) }}
              </span>
            </span>
            <span v-if="row.job_name">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">job</span>
              {{ " " }}
              <span class="font-mono font-medium text-slate-700">{{ row.job_name }}</span>
            </span>
          </div>
        </div>

        <div v-if="openId === row.id" class="mt-3 rounded-xl bg-slate-50 p-3 text-xs text-slate-700" @click.stop>
          <p class="mb-2 text-[11px] text-slate-600">
            <TaskIdLink :task-id="row.id" />
          </p>
          <p
            v-if="taskParameterLine(row.parameters)"
            class="mb-3 break-all rounded-lg bg-slate-900 px-3 py-2 font-mono text-[11px] text-slate-100"
          >
            {{ taskParameterLine(row.parameters) }}
          </p>
          <dl class="mb-3 grid gap-2 sm:grid-cols-[7rem_1fr]">
            <dt class="text-[10px] uppercase tracking-wider text-slate-400">Requested ref</dt>
            <dd class="font-mono">{{ row.requested_ref }}</dd>
            <dt class="text-[10px] uppercase tracking-wider text-slate-400">Resolved sha</dt>
            <dd class="break-all font-mono">{{ row.resolved_sha }}</dd>
            <dt class="text-[10px] uppercase tracking-wider text-slate-400">Created</dt>
            <dd>{{ formatTime(row.created_at) }}</dd>
            <dt class="text-[10px] uppercase tracking-wider text-slate-400">Started</dt>
            <dd>{{ formatTime(row.started_at) }}</dd>
            <dt class="text-[10px] uppercase tracking-wider text-slate-400">Finished</dt>
            <dd>{{ formatTime(row.finished_at) }}</dd>
          </dl>

          <p v-if="store.taskResultLoading[row.id]" role="status">
            <LoadingValue loading />
          </p>
          <p v-else-if="store.taskResultErrors[row.id]" class="text-rose-700">
            {{ store.taskResultErrors[row.id] }}
          </p>
          <div v-else-if="store.taskResults[row.id]" class="space-y-2">
            <div class="flex flex-wrap gap-3">
              <span>
                <span class="text-[10px] uppercase tracking-wider text-slate-400">exit code</span>
                {{ " " }}{{ store.taskResults[row.id].exit_code ?? "—" }}
              </span>
              <span
                v-if="store.taskResults[row.id].truncated"
                class="rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-800"
              >
                output truncated
              </span>
            </div>
            <div v-if="store.taskResults[row.id].stdout">
              <p class="mb-1 text-[10px] uppercase tracking-wider text-slate-400">stdout</p>
              <pre class="max-h-64 overflow-auto whitespace-pre-wrap rounded-md bg-slate-900 p-3 font-mono text-[11px] text-slate-100">{{ store.taskResults[row.id].stdout }}</pre>
            </div>
            <div v-if="store.taskResults[row.id].stderr">
              <p class="mb-1 text-[10px] uppercase tracking-wider text-slate-400">stderr</p>
              <pre class="max-h-64 overflow-auto whitespace-pre-wrap rounded-md bg-slate-900 p-3 font-mono text-[11px] text-rose-200">{{ store.taskResults[row.id].stderr }}</pre>
            </div>
          </div>
          <p v-else-if="!terminalTask(row.status)" class="text-slate-400">
            Result becomes available after the task finishes.
          </p>
        </div>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { ref, watch, computed } from "vue";
import LoadingValue from "@/components/LoadingValue.vue";
import StatusDot from "@/components/StatusDot.vue";
import TaskIdLink from "@/components/TaskIdLink.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { formatDuration, formatTime, relativeTime, shortGitRef } from "@/utils/format";
import { listState } from "@/utils/listState";
import { taskDurationMs, taskParameterLine, taskStatusDot, terminalTask } from "@/utils/taskRunner";

const props = defineProps({
  title: { type: String, default: "Operator tasks" },
  subtitle: { type: String, default: "Newest first" },
  tasks: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  emptyText: { type: String, default: "No retained tasks match this filter" },
  highlightId: { type: String, default: "" },
  keepOpen: { type: Boolean, default: false },
});

const store = useCatalogStore();
const openId = ref(null);
const state = computed(() => listState({ loading: props.loading, count: props.tasks.length }));

function duration(row) {
  return formatDuration(taskDurationMs(row));
}

function statusLabel(status) {
  return String(status || "unknown").replaceAll("_", " ");
}

function statusClass(status) {
  if (status === "succeeded") return "bg-emerald-50 text-emerald-700";
  if (status === "failed" || status === "timed_out") return "bg-rose-50 text-rose-700";
  if (status === "running" || status === "claimed" || status === "job_created") {
    return "bg-amber-50 text-amber-800";
  }
  return "bg-slate-100 text-slate-600";
}

function toggle(row) {
  if (props.keepOpen && openId.value === row.id) return;
  openId.value = openId.value === row.id ? null : row.id;
}

watch(
  () => props.highlightId,
  (id) => {
    if (id) openId.value = id;
  },
  { immediate: true }
);

watch(
  () => (props.keepOpen ? props.tasks[0]?.id : null),
  (id) => {
    if (id) openId.value = id;
  },
  { immediate: true }
);

watch(
  () => [openId.value, props.tasks.find((row) => row.id === openId.value)?.status],
  ([id, status]) => {
    if (id && terminalTask(status)) store.loadTaskResult(id);
  }
);
</script>
