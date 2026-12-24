<template>
  <div :class="embedded ? '' : 'card'">
    <div v-if="title || subtitle || $slots.title || $slots['under-heading']" class="border-b border-slate-100 px-5 py-4">
      <h3 v-if="title || $slots.title" class="text-heading-md">
        <slot name="title">{{ title }}</slot>
      </h3>
      <p v-if="subtitle" class="text-caption" :class="title || $slots.title ? 'mt-0.5' : ''">{{ subtitle }}</p>
      <slot name="under-heading" />
    </div>

    <p v-if="state === 'loading'" class="px-5 py-10 text-center" role="status">
      <LoadingValue loading />
    </p>
    <p v-else-if="state === 'empty'" class="px-5 py-10 text-center text-sm text-slate-400">
      {{ emptyText }}
    </p>

    <ul class="divide-y divide-slate-100">
      <li
        v-for="row in rows"
        :key="row.key"
        :class="[
          'transition',
          row.issue && isIssueOpen(row.issue) ? 'bg-sky-50/80' : 'hover:bg-slate-100',
        ]"
      >
        <div
          v-if="row.issue"
          role="button"
          tabindex="0"
          class="cursor-pointer px-5 py-3"
          :aria-expanded="isIssueOpen(row.issue)"
          @click="toggleIssue(row.issue)"
          @keydown.enter.self.prevent="toggleIssue(row.issue)"
          @keydown.space.self.prevent
          @keyup.space.self.prevent="toggleIssue(row.issue)"
        >
          <div class="flex flex-wrap items-center gap-2">
            <StatusDot :status="statusDot(groupStatus(row.ops))" :title="groupStatusTitle(row.ops)" />
            <span class="action-pill action-other">manual</span>
            <a
              :href="jiraBrowseUrl(row.issue)"
              :title="`Open ${row.issue} in Jira`"
              target="_blank"
              rel="noopener noreferrer"
              class="text-sm font-semibold text-slate-800 hover:text-blue-700"
              @click.stop
            >
              {{ row.issue }}
            </a>
            <span
              v-if="groupTaskState(row.ops) === 'done'"
              class="rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700"
            >
              closed
            </span>
            <span v-if="realTaskOperations(row.ops).length" class="text-sm text-slate-600">
              {{ realTaskOperations(row.ops).length }}
              {{ realTaskOperations(row.ops).length === 1 ? "operation" : "operations" }}
            </span>
            <span v-else class="text-sm font-medium text-slate-600">Completed task</span>
            <span v-if="taskActionDigest(row.ops)" class="text-sm text-slate-500">{{ taskActionDigest(row.ops) }}</span>
            <span class="text-xs text-slate-400">{{ relativeTime(taskOccurredAt(row.ops)) }}</span>
            <svg
              viewBox="0 0 20 20"
              fill="none"
              aria-hidden="true"
              class="ml-auto h-4 w-4 shrink-0 text-slate-400 transition-transform"
              :class="isIssueOpen(row.issue) ? 'rotate-90 text-sky-600' : ''"
            >
              <path d="m7.5 4.5 5 5-5 5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </div>
          <div v-if="groupEnvironments(row.ops).length" class="mt-1.5 text-xs text-slate-600">
            <span class="text-[10px] uppercase tracking-wider text-slate-400">env</span>
            {{ " " }}
            <span class="font-medium text-slate-700">{{ groupEnvironments(row.ops).join(", ") }}</span>
          </div>
        </div>
        <ul
          v-show="!row.issue || isIssueOpen(row.issue)"
          :class="row.issue ? 'mx-5 mb-3 overflow-hidden rounded-lg border border-slate-200 bg-white divide-y divide-slate-100' : ''"
        >
          <li
            v-if="taskCompletionMarker(row.ops)"
            class="bg-slate-50/60 px-4 py-3 text-xs text-slate-600"
          >
            <p v-if="!realTaskOperations(row.ops).length">
              Completed before operation-level logging was available.
            </p>
            <div
              class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-500"
              :class="realTaskOperations(row.ops).length ? '' : 'mt-2'"
            >
              <span>
                <span class="uppercase tracking-wider text-slate-400">completed</span>
                {{ " " }}{{ formatTime(taskCompletionMarker(row.ops).occurred_at) }}
              </span>
              <span v-if="taskCompletionMarker(row.ops).payload?.domain">
                <span class="uppercase tracking-wider text-slate-400">domain</span>
                {{ " " }}{{ taskCompletionMarker(row.ops).payload.domain }}
              </span>
              <span v-if="taskCompletionMarker(row.ops).payload?.source_path" class="min-w-0">
                <span class="uppercase tracking-wider text-slate-400">source</span>
                {{ " " }}<span class="break-all font-mono">{{ taskCompletionMarker(row.ops).payload.source_path }}</span>
              </span>
              <span v-if="taskCompletionMarker(row.ops).payload?.source_commit">
                <span class="uppercase tracking-wider text-slate-400">commit</span>
                {{ " " }}<span class="font-mono">{{ taskCompletionMarker(row.ops).payload.source_commit }}</span>
              </span>
              <span v-if="taskCompletionMarker(row.ops).payload?.date_source">
                <span class="uppercase tracking-wider text-slate-400">date source</span>
                {{ " " }}{{ taskCompletionMarker(row.ops).payload.date_source }}
              </span>
            </div>
          </li>
          <li
            v-if="row.issue && realTaskOperations(row.ops).length"
            class="bg-slate-50 px-4 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400"
          >
            Attempts in this task
          </li>
          <li
            v-for="op in realTaskOperations(row.ops)"
            :key="op.operation_id"
            :class="[
              row.issue ? 'px-4 py-3 transition' : 'px-5 py-3 transition',
              op.operation_id === highlightId ? 'bg-sky-50/80' : 'hover:bg-slate-100',
            ]"
          >
        <div
          role="button"
          tabindex="0"
          class="cursor-pointer"
          :aria-expanded="detail?.operation_id === op.operation_id"
          @click="toggle(op.operation_id)"
          @keydown.enter.self.prevent="toggle(op.operation_id)"
          @keydown.space.self.prevent
          @keyup.space.self.prevent="toggle(op.operation_id)"
        >
          <div class="flex flex-wrap items-center gap-2">
            <StatusDot
              :status="statusDot(displayStatus(op))"
              :title="isProbablyStalled(op) ? 'probably aborted (still running in the log)' : op.status"
            />
            <span class="action-pill" :class="actionClass(op)">{{ operationTitle(op) }}</span>
            <span
              v-if="resourceChangeMark(op)"
              class="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500"
              :title="resourceChangeMark(op).title"
            >
              {{ resourceChangeMark(op).text }}
            </span>
            <template v-if="operationKind(op) === 'tool'">
              <span class="text-xs font-medium text-slate-500">{{ op.payload.read_only ? "Read-only" : "Mutating" }}</span>
              <span v-if="op.payload.git_commit" class="font-mono text-xs text-slate-500" :title="op.payload.git_commit">
                {{ [op.payload.git_branch, op.payload.git_commit.slice(0, 7)].filter(Boolean).join(" · ") }}
              </span>
            </template>
            <span v-if="manualSummary(op)" class="text-sm font-medium text-slate-800">{{ manualSummary(op) }}</span>
            <a
              v-if="op.payload?.issue && manualSummary(op) && !row.issue"
              :href="jiraBrowseUrl(op.payload.issue)"
              :title="`Open ${op.payload.issue} in Jira`"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium text-slate-500 hover:text-blue-700"
              @click.stop
            >
              {{ op.payload.issue }}
            </a>
            <span
              v-if="isProbablyStalled(op)"
              class="rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-800"
              title="No finish event in over 1 hour. The job was probably aborted."
            >
              probably aborted
            </span>
            <span v-if="failureSummary(op)" class="font-mono text-[11px] text-rose-700">
              {{ failureSummary(op) }}
            </span>
            <span class="text-xs text-slate-400">{{ relativeTime(op.occurred_at) }}</span>
            <span v-if="formatDuration(op.duration_ms)" class="text-xs text-slate-400">
              · took {{ formatDuration(op.duration_ms) }}
            </span>
          </div>

          <div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
            <span>
              <span class="text-[10px] uppercase tracking-wider text-slate-400">by</span>
              {{ " " }}
              <RouterLink
                v-if="byLink(op)"
                :to="byLink(op)"
                class="font-medium text-slate-700 hover:text-blue-700"
                :title="`Operations by ${initiator(op)}`"
                @click.stop
              >{{ initiator(op) }}</RouterLink>
              <span v-else class="font-medium text-slate-700">{{ initiator(op) }}</span>
            </span>
            <span v-if="services(op).length">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">
                {{ services(op).length === 1 ? "service" : "services" }}
              </span>
              {{ " " }}
              <span class="font-medium text-slate-700">
                <template v-for="(service, index) in serviceLinks(op)" :key="service.name">
                  <template v-if="index">, </template>
                  <RouterLink
                    v-if="service.to"
                    :to="service.to"
                    class="hover:text-blue-700"
                    @click.stop
                  >{{ service.name }}</RouterLink>
                  <template v-else>{{ service.name }}</template>
                </template>
              </span>
            </span>
            <span v-if="imageLabel(op)">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">image</span>
              {{ " " }}
              <RouterLink
                v-if="operationImageService(op, store.services)"
                :to="operationImageService(op, store.services)"
                class="font-medium text-slate-700 hover:text-blue-700"
                @click.stop
              >{{ imageLabel(op) }}</RouterLink>
              <span v-else class="font-medium text-slate-700">{{ imageLabel(op) }}</span>
            </span>
            <span v-else-if="op.payload.selector">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">selector</span>
              {{ " " }}
              <span class="font-mono font-medium text-slate-700">{{ op.payload.selector }}</span>
            </span>
            <span v-if="commitSha(op)">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">commit</span>
              {{ " " }}
              <a
                v-if="commitHref(op)"
                :href="commitHref(op)"
                target="_blank"
                rel="noopener noreferrer"
                class="font-mono font-medium text-slate-700 hover:text-blue-700"
                :title="gitlabAtTitle(op.payload.commit_sha, [])"
                @click.stop
              >
                {{ commitSha(op) }}
              </a>
              <span v-else class="font-mono font-medium text-slate-700" :title="op.payload.commit_sha">
                {{ commitSha(op) }}
              </span>
            </span>
            <span v-if="op.payload.stack">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">stack</span>
              {{ " " }}
              <RouterLink
                v-if="operationStackLink(op)"
                :to="operationStackLink(op)"
                class="font-medium text-slate-700 hover:text-blue-700"
                @click.stop
              >{{ op.payload.stack }}</RouterLink>
              <span v-else class="font-medium text-slate-700">{{ op.payload.stack }}</span>
            </span>
            <span v-if="operationSecretsCommit(op)">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">secrets</span>
              {{ " " }}
              <a
                :href="operationSecretsCommit(op).href"
                target="_blank"
                rel="noopener noreferrer"
                class="font-mono font-medium text-slate-700 hover:text-blue-700"
                :title="`Secrets repository commit ${operationSecretsCommit(op).sha}, the version this run read`"
                @click.stop
              >
                {{ operationSecretsCommit(op).short }}
              </a>
            </span>
            <span v-if="isAnsibleOperation(op) && ansibleTarget(op.payload)">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">target</span>
              {{ " " }}
              <RouterLink
                v-if="operationAnsibleTargetLink(op.payload, store.ansibleInventories)"
                :to="operationAnsibleTargetLink(op.payload, store.ansibleInventories)"
                class="font-medium text-slate-700 hover:text-blue-700"
                @click.stop
              >{{ ansibleTarget(op.payload) }}</RouterLink>
              <span v-else class="font-medium text-slate-700">{{ ansibleTarget(op.payload) }}</span>
            </span>
            <span v-if="isAnsibleOperation(op) && op.payload.playbook">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">playbook</span>
              {{ " " }}
              <span class="font-mono font-medium text-slate-700">{{ op.payload.playbook }}</span>
            </span>
            <span v-if="arrangerRun(op.execution) && !op.payload.tests_ref">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">arranger</span>
              {{ " " }}
              <a
                v-if="arrangerRun(op.execution).href"
                :href="arrangerRun(op.execution).href"
                target="_blank"
                rel="noopener noreferrer"
                class="font-medium text-slate-700 hover:text-blue-700"
                :title="arrangerRun(op.execution).title"
                @click.stop
              >
                {{ arrangerRun(op.execution).text }}
              </a>
              <span v-else class="font-medium text-slate-700" :title="arrangerRun(op.execution).title">
                {{ arrangerRun(op.execution).text }}
              </span>
            </span>
            <span v-if="op.payload.counts" class="inline-flex items-center gap-2">
              <span>
                <span class="font-medium text-emerald-700">{{ op.payload.counts.passed }}</span>
                passed
                <span
                  class="ml-1 font-medium"
                  :class="op.payload.counts.failed ? 'text-red-700' : 'text-slate-400'"
                >
                  {{ op.payload.counts.failed }}
                </span>
                failed
                <span v-if="op.payload.counts.skipped" class="ml-1 text-slate-400">
                  {{ op.payload.counts.skipped }} skipped
                </span>
              </span>
              <span
                class="inline-flex h-1.5 w-24 overflow-hidden rounded-full bg-slate-200"
                :title="countTitle(op.payload.counts)"
              >
                <span class="h-full bg-emerald-500" :style="{ width: `${countBar(op.payload.counts).passed}%` }" />
                <span class="h-full bg-red-500" :style="{ width: `${countBar(op.payload.counts).failed}%` }" />
                <span class="h-full bg-slate-400" :style="{ width: `${countBar(op.payload.counts).skipped}%` }" />
              </span>
            </span>
            <a
              v-if="op.payload.report_url"
              :href="op.payload.report_url"
              title="Open the test report"
              target="_blank"
              rel="noopener noreferrer"
              class="rounded-md bg-orange-50 px-2 py-0.5 text-[11px] font-medium text-orange-800 hover:bg-orange-100"
              @click.stop
            >
              {{ reportLabel(op.payload) }}
            </a>
            <a
              v-if="op.payload.ctrf_url"
              :href="op.payload.ctrf_url"
              title="Open the CTRF report"
              target="_blank"
              rel="noopener noreferrer"
              class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-200"
              @click.stop
            >
              CTRF
            </a>
            <span v-if="op.payload.tests_ref">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">tests</span>
              {{ " " }}
              <span class="font-medium text-slate-700">{{ op.payload.tests_ref }}</span>
            </span>
            <span v-if="showEnvironment && op.payload.environment">
              <span class="text-[10px] uppercase tracking-wider text-slate-400">env</span>
              {{ " " }}
              <RouterLink
                :to="{ name: 'environment', params: { envName: op.payload.environment } }"
                class="font-medium text-slate-700 hover:text-blue-700"
                @click.stop
              >
                {{ op.payload.environment }}
              </RouterLink>
            </span>
            <CodebuildPills :op="op" />
            <RouterLink
              v-if="invocationId(op)"
              :to="{ name: 'audit', query: { invocation: invocationId(op) } }"
              class="log-pill log-pill-audit"
              title="CLI audit row for this inv"
              @click.stop
            >
              audit
            </RouterLink>
          </div>
        </div>

        <div
          v-if="detail?.operation_id === op.operation_id"
          class="mt-3 rounded-xl bg-slate-50 p-3"
          @click.stop
        >
          <p class="mb-2 text-[11px] text-slate-600">
            <OperationIdLink :operation-id="op.operation_id" />
          </p>
          <p class="mb-3 break-all rounded-lg bg-slate-900 px-3 py-2 font-mono text-[11px] text-slate-100">
            {{ displayedCliCommand(op) || "—" }}
          </p>
          <section v-if="op.execution?.trace_id" class="mb-3" aria-label="Chain">
            <h4 class="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Chain</h4>
            <p v-if="store.traceErrors[op.execution.trace_id]" class="text-xs text-red-700">
              Could not read the chain: {{ store.traceErrors[op.execution.trace_id] }}
            </p>
            <ol v-else-if="chainOf(op).length" class="space-y-1 text-xs text-slate-700">
              <li v-for="step in chainOf(op)" :key="step.invocationId">
                <span class="font-mono">{{ step.task }}</span>
                · {{ step.status }}
                <span v-if="step.parentId" class="text-slate-400">· started by {{ step.parentId }}</span>
              </li>
            </ol>
            <p v-else-if="store.traces[op.execution.trace_id] === undefined" role="status">
              <LoadingValue loading />
            </p>
            <p v-else class="text-xs text-slate-500">No CLI runs recorded for this chain.</p>
          </section>
          <div v-if="op.payload.ctrf" class="mb-3">
            <CtrfPanel :ctrf="op.payload.ctrf" />
          </div>
          <section v-if="displayStatus(op) === 'failed'" class="mb-3" aria-label="Error">
            <h4 class="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Error</h4>
            <p
              v-if="errorOf(op).kind === 'text'"
              class="whitespace-pre-wrap break-words rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 font-mono text-[11px] text-rose-800"
            >
              {{ errorOf(op).text }}
            </p>
            <p v-else-if="errorOf(op).kind === 'loading'" role="status"><LoadingValue loading /></p>
            <p v-else-if="errorOf(op).kind === 'failed'" class="text-xs text-red-700">
              Could not read the CLI audit row: {{ errorOf(op).text }}
            </p>
            <p v-else class="text-xs text-slate-500">Error text not recorded</p>
          </section>
          <ol class="space-y-2">
            <li
              v-for="event in detail.events"
              :id="operationEventAnchor(event.event_id)"
              :key="event.event_id"
              class="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
              :class="route.hash === `#${operationEventAnchor(event.event_id)}` ? 'ring-2 ring-sky-300' : ''"
            >
              <div class="flex flex-wrap items-center gap-2">
                <StatusDot
                  :status="statusDot(eventDotState(event.status, displayStatus(op) === 'running'))"
                  :title="eventDotState(event.status, displayStatus(op) === 'running')"
                />
                <span class="font-semibold">{{ event.event_type }}</span>
                <span class="text-slate-400">{{ formatTime(event.occurred_at) }}</span>
                <RouterLink
                  :to="operationPageTo(op.operation_id, event.event_id)"
                  class="text-[10px] font-semibold uppercase tracking-wider text-slate-400 hover:text-blue-700"
                  title="Link to this event"
                  @click.stop
                >link</RouterLink>
              </div>
              <pre
                class="custom-scrollbar mt-2 max-h-40 overflow-auto rounded bg-slate-900 p-2 text-[10px] text-slate-100"
              >{{ JSON.stringify(payloadWithoutFullCtrf(event.payload), null, 2) }}</pre>
            </li>
          </ol>
        </div>
          </li>
        </ul>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";
import OperationIdLink from "@/components/OperationIdLink.vue";
import CtrfPanel from "@/components/CtrfPanel.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import CodebuildPills from "@/components/CodebuildPills.vue";
import StatusDot from "@/components/StatusDot.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { barPercents } from "@/utils/ctrf";
import { listState } from "@/utils/listState";
import { errorBlock, failureSummary, resourceChangeMark } from "@/utils/operationSummary";
import { chainSteps } from "@/utils/traceChain";
import { ansibleTarget } from "@/utils/ansibleRun";
import { arrangerRun } from "@/utils/arrangerRun";
import { gitlabAtTitle } from "@/utils/gitlabRef";
import {
  buildCommitHref,
  operationAnsibleTargetLink,
  operationByLink,
  operationImageService,
  operationServiceLinks,
  operationStackLink,
} from "@/utils/operationLinks";
import { operationSecretsCommit } from "@/utils/tenantSecretsStack";
import { eventDotState } from "@/utils/eventDot";
import { displayedCliCommand } from "@/utils/cliCommand";
import { operationEventAnchor, operationPageTo } from "@/utils/operationPage";
import { reportLabel } from "@/utils/reportLink";
import {
  realTaskOperations,
  taskActionDigest,
  taskCompletionMarker,
  taskOccurredAt,
  visibleOperationRows,
} from "@/utils/manualTaskGroups";
import {
  actionClass,
  channelInitiator,
  displayStatus,
  formatDuration,
  formatTime,
  isBuildOperation,
  isProbablyStalled,
  jiraBrowseUrl,
  manualSummary,
  operationKind,
  operationTitle,
  readablePayload,
  relativeTime,
  shortGitRef,
  statusDot,
} from "@/utils/format";

const isAnsibleOperation = (op) => operationKind(op) === "ansible";

const props = defineProps({
  title: { type: String, default: "Recent operations" },
  subtitle: { type: String, default: "Newest first" },
  operations: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  detail: { type: Object, default: null },
  showEnvironment: { type: Boolean, default: true },
  emptyText: { type: String, default: "No operations recorded" },
  embedded: { type: Boolean, default: false },
  groupIssues: { type: Boolean, default: true },
  highlightId: { type: String, default: "" },
  keepOpen: { type: Boolean, default: false },
});

const emit = defineEmits(["open", "close-detail"]);

const store = useCatalogStore();
const route = useRoute();
const openIssues = ref({});

function errorOf(op) {
  const id = invocationId(op);
  return errorBlock({
    invocationId: id,
    record: id ? store.operationInvocations[id] : undefined,
    failure: id ? store.operationInvocationErrors[id] : null,
  });
}

watch(
  () => props.detail?.operation_id,
  (operationId) => {
    const op = props.operations.find((item) => item.operation_id === operationId);
    if (op && displayStatus(op) === "failed") store.loadOperationInvocation(invocationId(op));
    if (op?.execution?.trace_id) store.loadTrace(op.execution.trace_id);
  },
  { immediate: true }
);

const rows = computed(() => visibleOperationRows(props.operations, props.groupIssues));
const state = computed(() => listState({ loading: props.loading, count: props.operations.length }));

function isIssueOpen(issue) {
  return !!openIssues.value[issue];
}

function toggleIssue(issue) {
  openIssues.value = { ...openIssues.value, [issue]: !openIssues.value[issue] };
}

function groupTaskState(ops) {
  if (ops.some((op) => op.payload?.task_state === "done")) return "done";
  if (ops.some((op) => String(op.execution?.source_path || "").includes("/tasks/done/"))) return "done";
  return "active";
}

function groupStatus(ops) {
  if (groupTaskState(ops) === "done") return "succeeded";
  if (ops.some((op) => displayStatus(op) === "failed")) return "failed";
  if (ops.some((op) => displayStatus(op) === "running")) return "running";
  return "idle";
}

function groupStatusTitle(ops) {
  if (groupTaskState(ops) === "done") return "Jira task closed";
  if (ops.some((op) => displayStatus(op) === "failed")) return "Active task with a failed attempt";
  if (ops.some((op) => displayStatus(op) === "running")) return "Active task with a running attempt";
  return "Active Jira task";
}


function groupEnvironments(ops) {
  const names = [];
  for (const op of ops) {
    const env = op.payload?.environment;
    if (env && !names.includes(env)) names.push(env);
  }
  return names;
}

function toggle(operationId) {
  if (props.keepOpen && props.detail?.operation_id === operationId) return;
  if (props.detail?.operation_id === operationId) emit("close-detail");
  else emit("open", operationId);
}

function initiator(op) {
  return op.origin?.name || channelInitiator(op.execution?.initiator, op.execution?.mode) || "unknown";
}

/** The journal on the name a row shows in **by**, in a window that holds this run. */
function byLink(op) {
  return operationByLink(initiator(op), op.occurred_at);
}

function chainOf(op) {
  return chainSteps(store.traces[op.execution.trace_id]);
}

function invocationId(op) {
  return op.invocation_id || op.execution?.invocation_id || null;
}

function services(op) {
  return readablePayload(op.payload)?.services || [];
}

const knownServices = computed(() => new Set(store.services.map((service) => service.name)));

function serviceLinks(op) {
  return operationServiceLinks(services(op), knownServices.value);
}

function imageLabel(op) {
  const image = op.payload?.image;
  if (!image) return null;
  const tag = op.payload?.tag;
  return tag ? `${image}:${tag}` : image;
}

/** The commit in the repo that built the image, when the catalog names exactly one. */
function commitHref(op) {
  return isBuildOperation(op) ? buildCommitHref(op, store.services) : "";
}

/** Finished builds carry the app's commit; running ones usually do not yet. */
function commitSha(op) {
  if (!isBuildOperation(op)) return null;
  return shortGitRef(op.payload?.commit_sha);
}

function countBar(counts) {
  return barPercents({
    tests: (counts.passed || 0) + (counts.failed || 0) + (counts.skipped || 0),
    passed: counts.passed || 0,
    failed: counts.failed || 0,
    skipped: counts.skipped || 0,
  });
}

function countTitle(counts) {
  return `${counts.passed} passed, ${counts.failed} failed, ${counts.skipped || 0} skipped`;
}

function payloadWithoutFullCtrf(payload) {
  const readable = readablePayload(payload);
  if (!readable?.ctrf) return readable;
  const summary = readable.ctrf.results.summary;
  return {
    ...readable,
    ctrf: {
      reportFormat: readable.ctrf.reportFormat,
      specVersion: readable.ctrf.specVersion,
      generatedBy: readable.ctrf.generatedBy,
      summary,
      tests: `${summary.tests} tests — full document in the CTRF panel`,
    },
  };
}
</script>
