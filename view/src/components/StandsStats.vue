<template>
  <div class="space-y-6">
    <p v-if="store.errors.standStats" class="card px-5 py-4 text-sm text-red-700">
      {{ store.errors.standStats }}
    </p>

    <template v-else-if="report">
      <section class="card overflow-hidden">
        <div class="grid grid-cols-2 divide-x divide-slate-100 sm:grid-cols-6">
          <div
            v-for="card in summaryCards"
            :key="card.label"
            class="px-5 py-5"
            :title="card.title"
          >
            <p class="text-[11px] uppercase tracking-wider text-slate-400">{{ card.label }}</p>
            <p class="mt-1 text-2xl font-semibold tabular-nums" :class="card.tone">
              {{ card.value }}
            </p>
            <p class="text-caption mt-1">{{ card.caption }}</p>
          </div>
        </div>
      </section>

      <div class="grid gap-6 lg:grid-cols-2">
        <section class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Stands up per day <InfoTip class="ml-1">How many stands were up at the end of each day; today reads now.</InfoTip></h2>
          <StackedBarChart class="mt-4" :points="upPoints" :series="STAND_UP_SERIES" totals />
        </section>

        <section class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Operations per day <InfoTip class="ml-1">Applies and deletes that finished on the stands.</InfoTip></h2>
          <div class="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500">
            <span
              v-for="s in STAND_OPERATION_SERIES"
              :key="s.key"
              class="inline-flex items-center gap-1.5"
            >
              <span class="h-2 w-2 rounded-sm" :class="s.color" />
              {{ s.label }}
            </span>
          </div>
          <StackedBarChart
            class="mt-4"
            :points="operationPoints"
            :series="STAND_OPERATION_SERIES"
            totals
          />
        </section>
      </div>

      <section class="card px-5 py-5">
        <h2 class="text-sm font-semibold text-slate-800">Ops and sessions <InfoTip class="ml-1">Applies, deletes and sessions in this window, one row per stand that has been used. Who holds a stand, and how long it has been idle, is Catalog → Stands.</InfoTip></h2>
        <table class="mt-3 w-full text-xs">
          <thead class="text-[10px] uppercase tracking-wider text-slate-400">
            <tr>
              <th class="py-1 text-left font-medium">Stand</th>
              <th class="py-1 text-right font-medium">Ops</th>
              <th class="py-1 text-right font-medium">Sessions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="stand in usedStands" :key="stand.environment" class="border-t border-slate-100">
              <td class="truncate py-1.5 font-medium" :title="stand.environment">
                <RouterLink
                  class="hover:underline"
                  :to="withDays({ name: 'environment', params: { envName: stand.environment } }, store.statsDays)"
                >
                  {{ stand.environment }}
                </RouterLink>
              </td>
              <td class="py-1.5 text-right tabular-nums text-slate-600">{{ formatCount(stand.operations) }}</td>
              <td class="py-1.5 text-right tabular-nums text-slate-600">{{ formatCount(stand.sessions) }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="!usedStands.length" class="py-6 text-center text-xs text-slate-400">
          No stand has been used yet.
        </p>
      </section>

      <div class="grid gap-6 lg:grid-cols-2">
        <section class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">How long a stand lives <InfoTip class="ml-1">{{ sessionsCaption }} A session opens on a successful apply to a stand that was down and closes on the next successful delete.</InfoTip></h2>
          <div v-if="sessionBars.length" class="mt-4 space-y-2">
            <div
              v-for="bar in sessionBars"
              :key="bar.bucket"
              class="flex items-center gap-3 text-xs"
            >
              <span class="w-10 shrink-0 text-right tabular-nums text-slate-500">{{ bar.bucket }}</span>
              <div class="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                <div class="h-full rounded-full bg-emerald-500" :style="{ width: `${bar.share}%` }" />
              </div>
              <span class="w-6 shrink-0 text-right font-semibold tabular-nums">{{ formatCount(bar.sessions) }}</span>
            </div>
          </div>
          <p v-else class="py-6 text-center text-xs text-slate-400">No session opened in this window.</p>
        </section>

        <section class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">stand.* tasks <InfoTip class="ml-1">From the CLI audit. Durations are over the runs that succeeded.</InfoTip></h2>
          <table v-if="report.tasks.length" class="mt-3 w-full text-xs">
            <thead class="text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th class="py-1 text-left font-medium">Task</th>
                <th class="py-1 text-right font-medium">Runs</th>
                <th class="py-1 text-right font-medium">Failed</th>
                <th class="py-1 text-right font-medium">p50</th>
                <th class="py-1 text-right font-medium">p90</th>
                <th class="py-1 text-right font-medium">Slowest</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in report.tasks" :key="row.task" class="border-t border-slate-100">
                <td class="py-1.5 font-mono text-[11px]">{{ row.task }}</td>
                <td class="py-1.5 text-right font-semibold tabular-nums">{{ formatCount(row.runs) }}</td>
                <td
                  class="py-1.5 text-right tabular-nums"
                  :class="row.failed ? 'text-rose-700' : 'text-slate-400'"
                >
                  {{ row.failed }}
                </td>
                <td class="py-1.5 text-right font-medium tabular-nums">{{ formatDuration(row.p50_ms) || "—" }}</td>
                <td class="py-1.5 text-right tabular-nums text-slate-500">{{ formatDuration(row.p90_ms) || "—" }}</td>
                <td class="py-1.5 text-right tabular-nums text-slate-400">{{ formatDuration(row.max_ms) || "—" }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="py-6 text-center text-xs text-slate-400">No stand.* task ran in this window.</p>
        </section>

        <section class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Failures and reclaims <InfoTip class="ml-1">What went wrong on a stand, and which teardowns the CLI did on its own.</InfoTip></h2>
          <table v-if="report.failures.length" class="mt-3 w-full text-xs">
            <thead class="text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th class="py-1 text-left font-medium">Outcome</th>
                <th class="py-1 text-left font-medium">Stage</th>
                <th class="py-1 text-right font-medium">Ops</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in report.failures"
                :key="`${row.outcome}:${row.stage}`"
                class="border-t border-slate-100"
              >
                <td class="py-1.5">
                  <span class="action-pill action-other">{{ row.outcome.replace("_", " ") }}</span>
                </td>
                <td class="py-1.5 text-slate-500">{{ row.stage || "—" }}</td>
                <td class="py-1.5 text-right font-semibold tabular-nums">{{ formatCount(row.operations) }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="mt-3 text-xs text-slate-400">Nothing failed on a stand in this window.</p>

          <table v-if="reclaims.length" class="mt-4 w-full text-xs">
            <tbody>
              <tr v-for="row in reclaims" :key="row.reason" class="border-t border-slate-100">
                <td class="py-1.5">
                  <span class="font-mono text-[11px]">{{ row.reason }}</span>
                  <span class="ml-1.5 text-slate-400">{{ row.meaning }}</span>
                </td>
                <td class="py-1.5 text-right font-semibold tabular-nums">{{ formatCount(row.operations) }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="mt-3 text-xs text-slate-400">No automatic teardown in this window.</p>
        </section>
      </div>
    </template>

    <p v-else class="card px-5 py-6 text-center" role="status"><LoadingValue loading /></p>
  </div>
</template>

<script setup>
import InfoTip from "@/components/InfoTip.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import StackedBarChart from "@/components/StackedBarChart.vue";
import { formatDuration } from "@/utils/format";
import { withDays } from "@/utils/opsDays";
import { formatCount } from "@/utils/formatCount";
import {
  STAND_OPERATION_SERIES,
  STAND_UP_SERIES,
  hoursLabel,
  reclaimRows,
  sessionBucketBars,
  standOperationPoints,
  standUpPoints,
} from "@/utils/standStats";

const store = useCatalogStore();

const report = computed(() => store.stands);
const summary = computed(() => report.value?.summary || {});

const summaryCards = computed(() => [
  {
    label: "Up",
    value: summary.value.up,
    caption: "active or expired",
    tone: "text-slate-900",
    title: "Stands whose last apply or delete was not a successful delete",
  },
  {
    label: "Active",
    value: summary.value.active,
    caption: "touched within ttl",
    tone: "text-emerald-700",
    title: "Up and idle for less than their ttl",
  },
  {
    label: "Expired",
    value: summary.value.expired,
    caption: "what stand.reap takes",
    tone: summary.value.expired ? "text-rose-700" : "text-slate-900",
    title: "Up and idle for the ttl or longer",
  },
  {
    label: "Free",
    value: summary.value.free,
    caption: "torn down",
    tone: "text-slate-900",
    title: "Last operation was a successful delete",
  },
  {
    label: "Claimed",
    value: summary.value.claimed,
    caption: "stand.up on its way",
    tone: summary.value.claimed ? "text-amber-700" : "text-slate-900",
    title: "Down, but taken less than a ttl ago; --take-vacant passes it by",
  },
  {
    label: "Never used",
    value: summary.value.never_used,
    caption: "no apply in the journal",
    tone: "text-slate-400",
    title: "No apply or delete recorded",
  },
]);

const usedStands = computed(() => report.value.stands.filter((s) => s.state !== "never"));
const upPoints = computed(() => standUpPoints(report.value));
const operationPoints = computed(() => standOperationPoints(report.value));
const sessionBars = computed(() =>
  report.value?.sessions?.opened ? sessionBucketBars(report.value.sessions) : []
);
const reclaims = computed(() => reclaimRows(report.value?.reclaims));

const sessionsCaption = computed(() => {
  const sessions = report.value?.sessions;
  if (!sessions?.opened) return "";
  const open = sessions.open ? `, ${sessions.open} still open` : "";
  return `${sessions.opened} opened in this window${open}; half of the closed ones lived ${hoursLabel(
    sessions.p50_hours
  )}, nine in ten under ${hoursLabel(sessions.p90_hours)}.`;
});
</script>
