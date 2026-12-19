<template>
  <section class="card px-5 py-4">
    <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <h2 class="text-sm font-semibold text-slate-800">
        Terraform drift
        <InfoTip class="ml-1">
          Stacks the nightly scan did not call clean. Changed outside: the live resources
          differ from the state. Not deployed: merged code is not applied yet.
        </InfoTip>
      </h2>
      <span class="ml-auto shrink-0 text-xs text-slate-400" :title="scanTitle">{{ scanLabel }}</span>
    </div>

    <div class="mt-3">
      <p v-if="store.errors.drift" class="text-sm text-red-700">{{ store.errors.drift }}</p>

      <p v-else-if="!store.hasDriftScan" class="text-sm text-slate-400">
        No scan data yet. The nightly drift scan has not reported to this API.
      </p>

      <template v-else>
        <div class="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-500">
          <span class="tabular-nums">{{ counts.scanned }} stacks scanned</span>
          <span v-if="counts.running" class="tabular-nums font-semibold text-sky-700">
            {{ counts.running }} still running
          </span>
          <span class="tabular-nums text-emerald-700">{{ counts.clean }} clean</span>
          <span class="tabular-nums" :class="counts.infra_drift ? 'font-semibold text-violet-700' : ''">
            {{ counts.infra_drift }} changed outside
          </span>
          <span class="tabular-nums text-violet-600">{{ counts.pending_changes }} not deployed</span>
          <span v-if="counts.error" class="tabular-nums">{{ counts.error }} could not be scanned</span>
          <span v-if="counts.skipped" class="tabular-nums text-slate-400">
            {{ counts.skipped }} excluded
          </span>
        </div>

        <div class="mt-2 flex flex-wrap items-center gap-2">
          <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
            <button
              v-for="option in SORT_OPTIONS"
              :key="option.id"
              type="button"
              class="rounded-md px-2.5 py-1 transition"
              :class="sortKey === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :title="option.title"
              @click="setSort(option.id)"
            >
              {{ option.label }}
            </button>
          </div>
          <button
            v-if="store.driftClean.length || store.driftSkipped.length"
            type="button"
            class="ml-auto rounded-md px-2 py-0.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-100"
            :title="
              showClean
                ? 'Show only the stacks that need someone'
                : 'Also list the stacks the scan found in sync'
            "
            @click="showClean = !showClean"
          >
            {{ showClean ? "findings only" : `show all ${counts.scanned} scanned` }}
          </button>
        </div>

        <div v-if="rows.length" class="mt-3 flex flex-wrap items-center gap-2">
          <input
            v-model="nameQuery"
            type="search"
            name="drift-filter"
            aria-label="Filter stacks by name"
            autocomplete="off"
            spellcheck="false"
            placeholder="Filter by name…"
            class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
          />
          <span class="ml-auto text-xs text-slate-400">{{ nameLabel }}</span>
        </div>

        <p v-if="!rows.length" class="mt-3 text-sm text-slate-400">
          Every scanned stack matches its state and its merged code.
        </p>
        <p v-else-if="!visibleRows.length" class="mt-3 text-sm text-slate-400">No stacks match.</p>

        <ul v-else class="custom-scrollbar mt-3 max-h-80 divide-y divide-slate-100 overflow-y-auto">
          <li v-for="row in visibleRows" :key="`${row.tenant}/${row.stack}`">
            <RouterLink
              :to="stackPageTo(row.tenant, row.stack)"
              class="-mx-2 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg px-2 py-2 text-[13px] transition hover:bg-slate-100"
              :title="`Open ${row.stack} in ${row.tenant}`"
            >
              <span class="min-w-0 truncate font-medium text-slate-800">{{ row.stack }}</span>
              <span class="shrink-0 text-[11px] text-slate-400">{{ row.tenant }}</span>
              <DriftBadge v-for="badge in driftBadges(row)" :key="badge.kind" :badge="badge" />
              <span
                v-if="staleRef(row)"
                class="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-500"
                :title="`Deployed from ${row.deployed_git_ref}, older than the ref the scan ran on`"
              >
                {{ staleRef(row) }}
              </span>
              <span class="ml-auto shrink-0 text-[11px] text-slate-400">
                {{ relativeTime(row.occurred_at) }}
                <template v-if="formatDuration(row.duration_ms)">
                  · {{ formatDuration(row.duration_ms) }}
                </template>
              </span>
            </RouterLink>
          </li>
        </ul>
      </template>
    </div>
  </section>
</template>

<script setup>
/**
 * Fleet-level view of the nightly terraform drift scan.
 *
 * Infra drift (live systems left recorded state — **changed outside**) and
 * pending changes (merged code never deployed — **not deployed**) are two
 * different signals and are counted separately. Rows
 * link to that stack's page in that tenant. Spec:
 * docs/specs/terraform-drift.md.
 */
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import DriftBadge from "@/components/DriftBadge.vue";
import InfoTip from "@/components/InfoTip.vue";
import { driftScanState } from "@/utils/driftScanState";
import { stackPageTo } from "@/utils/stackPage";
import { matchesNameQuery } from "@/utils/findingsTab";
import {
  driftBadges,
  formatDuration,
  formatTime,
  naturalNameCompare,
  relativeTime,
} from "@/utils/format";

const store = useCatalogStore();
const nameQuery = ref("");

const counts = computed(() => store.driftSummary);

const showClean = ref(false);

const SORT_OPTIONS = [
  {
    id: "severity",
    label: "severity",
    title: "Changed outside first, then not deployed, then scan failed",
  },
  { id: "tenant", label: "tenant", title: "A–Z by tenant, then stack" },
  { id: "stack", label: "stack", title: "A–Z by stack name, then tenant" },
  { id: "scanned", label: "scanned", title: "Most recently scanned first" },
];
const SORT_IDS = new Set(SORT_OPTIONS.map((option) => option.id));
const DRIFT_SORT_KEY = "arranger-view.home-drift-sort";

function readSort() {
  try {
    const raw = localStorage.getItem(DRIFT_SORT_KEY);
    if (SORT_IDS.has(raw)) return raw;
  } catch {
    /* private mode */
  }
  return "severity";
}

const sortKey = ref(readSort());

function setSort(id) {
  if (!SORT_IDS.has(id)) return;
  sortKey.value = id;
  try {
    localStorage.setItem(DRIFT_SORT_KEY, id);
  } catch {
    /* private mode */
  }
}

function rowName(row) {
  return `${row.tenant}/${row.stack}`;
}

function compareRows(a, b, key) {
  if (key === "tenant") {
    const diff = naturalNameCompare(a.tenant || "", b.tenant || "");
    if (diff) return diff;
    return naturalNameCompare(a.stack || "", b.stack || "");
  }
  if (key === "stack") {
    const diff = naturalNameCompare(a.stack || "", b.stack || "");
    if (diff) return diff;
    return naturalNameCompare(a.tenant || "", b.tenant || "");
  }
  const scanned = Date.parse(b.occurred_at || 0) - Date.parse(a.occurred_at || 0);
  if (scanned) return scanned;
  return naturalNameCompare(rowName(a), rowName(b));
}

const baseRows = computed(() =>
  showClean.value
    ? [...store.driftFindings, ...store.driftClean, ...store.driftSkipped]
    : store.driftFindings
);

const rows = computed(() => {
  if (sortKey.value === "severity") return baseRows.value;
  return baseRows.value.slice().sort((a, b) => compareRows(a, b, sortKey.value));
});

const visibleRows = computed(() =>
  rows.value.filter((row) => matchesNameQuery(nameQuery.value, [row.stack, row.tenant]))
);

const nameLabel = computed(() =>
  visibleRows.value.length ? `${visibleRows.value.length} of ${rows.value.length}` : "nothing matches"
);

const scanState = computed(() => driftScanState(store.driftRun));

const scanLabel = computed(() => {
  const state = scanState.value;
  if (!store.hasDriftScan || state.phase === "unknown") return "nightly scan";
  if (state.phase === "running") return "scan in progress";
  return `finished ${formatTime(state.at)} · ${relativeTime(state.at)}`;
});

/**
 * Every stack records the ref it was deployed from, and the scan reports it
 * rather than counting the restamp as a change. A ref that is not the one the
 * scan itself ran on means the stack is running older code.
 */
function staleRef(row) {
  if (!row.deployed_git_ref || row.deployed_git_ref === store.driftRun?.arranger_git_ref) {
    return null;
  }
  return row.deployed_git_ref.slice(0, 7);
}

const scanTitle = computed(() => {
  const state = scanState.value;
  if (state.phase === "running") {
    const started = state.at ? `started ${formatTime(state.at)}` : "started";
    const left =
      state.running === 1 ? "1 stack still running" : `${state.running} stacks still running`;
    return `Terraform drift scan in progress, ${started}. ${left}. Counts are partial.`;
  }
  if (state.phase === "finished") {
    return `Nightly terraform drift scan, finished ${formatTime(state.at)}`;
  }
  return "Nightly terraform drift scan";
});
</script>
