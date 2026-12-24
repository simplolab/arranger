<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <PagePath :crumbs="crumbs" />

      <NotFoundCard v-if="subject === 'missing'" :name="envName" />
      <template v-else>
      <header class="card px-5 py-5">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 class="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-heading-md">
              <CopyName :value="envName" class="shrink-0" />
              <CardStatus
                :status="standMoment.status"
                :ago="standAgo"
                :title="failureTo && failureSpansSeveral ? `${standTitle}. The link is the latest of those operations` : standTitle"
                :to="failureTo"
              />
            </h1>
            <p class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-600">
              <template v-if="lastOp">
                Last: {{ operationTitle(lastOp) }} by
                <span class="font-medium">{{ lastOp.initiator }}</span>
                · {{ relativeTime(lastOp.occurred_at) }}
                <span v-if="formatDuration(lastOp.duration_ms)">
                  · took {{ formatDuration(lastOp.duration_ms) }}
                </span>
                <CodebuildPills :op="lastOp" />
                <span
                  v-if="isProbablyStalled(lastOp)"
                  class="ml-1.5 rounded-md bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-800"
                  title="No finish event in over 1 hour. The job was probably aborted."
                >
                  probably aborted
                </span>
              </template>
              <template v-else>No recorded operations</template>
            </p>
            <div v-if="labels.length || slot || claim" class="mt-3 flex flex-wrap items-center gap-1.5">
              <ReleaseSlotBadge :environment="environment" />
              <span
                v-if="claim"
                class="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800"
                :title="formatTime(environment.labels.taken_at)"
              >
                {{ claim }}
              </span>
              <span
                v-for="[key, value] in labels"
                :key="key"
                class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600"
              >
                {{ key }}: {{ value }}
              </span>
              <span v-if="environment?.labels_updated_by" class="text-[11px] text-slate-400">
                set by {{ environment.labels_updated_by }} ·
                {{ relativeTime(environment.labels_updated_at) }}
              </span>
            </div>
          </div>
          <dl class="grid grid-cols-2 gap-x-6 gap-y-1 text-xs text-slate-500">
            <dt>Owner</dt>
            <dd class="text-slate-800">
              {{ owner.name }}
              <span v-if="!owner.claimed" class="text-slate-400">· unclaimed</span>
              <VacantBadge v-if="environmentIsVacant(environment)" :days="vacantTtlDays(environment)" class="ml-1.5 align-middle" />
            </dd>
            <dt>Tenant</dt>
            <dd class="text-slate-800">{{ environment?.tenant || "—" }}</dd>
            <dt>Config base</dt>
            <dd class="font-mono text-[11px] text-slate-800">{{ environment?.cluster_base || "—" }}</dd>
            <dt>All services</dt>
            <dd class="text-slate-800">{{ environment?.service_count ?? 0 }}</dd>
            <dt>Operations · 7d</dt>
            <dd class="text-slate-800">{{ environment?.operations_7d ?? 0 }}</dd>
            <dt>Last sync</dt>
            <dd class="text-slate-800">{{ relativeTime(environment?.last_synced_at) }}</dd>
          </dl>
        </div>
      </header>

      <div
        ref="splitEl"
        class="page-columns grid gap-5"
        :class="{ 'select-none': resizing }"
        :style="splitStyle"
      >
        <div class="min-w-0 space-y-5">
        <section class="card min-w-0">
          <div class="flex items-center gap-3 border-b border-slate-100 px-3 py-2">
            <div class="min-w-0">
              <h2 class="text-sm font-semibold text-slate-800">
                {{ store.snapshotsEnabled ? "Deployed services" : "Configured services" }}
                <template v-if="appCount != null">({{ appCount }})</template>
              </h2>
              <p v-if="k8sStateError" class="text-[11px] text-red-600">
                {{ k8sStateError }}
              </p>
            </div>
            <input
              v-model="serviceQuery"
              type="text"
              name="service-filter"
              aria-label="Filter services"
              autocomplete="off"
              spellcheck="false"
              placeholder="Filter…"
              class="search-field ml-auto w-36 shrink-0 rounded-md border border-slate-200 px-2 py-1 text-xs outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div
            v-if="filteredApps.length || pendingRows.length || (jobsOpen && filteredJobs.length)"
            class="border-b border-slate-100 bg-slate-50/70 py-1 text-[10px] uppercase tracking-wider text-slate-400"
            :class="ROW_GRID"
          >
            <span>Service</span>
            <span>Image tag</span>
            <span class="text-right">Arranger</span>
          </div>
          <ul class="custom-scrollbar max-h-[40rem] divide-y divide-slate-100 overflow-y-auto">
            <li
              v-for="name in pendingRows"
              :key="`pending-${name}`"
              class="items-center py-1 text-xs"
              :class="ROW_GRID"
              title="Rolling out now. It shows up here once the cluster reports it."
            >
              <CopyName :value="name" class="pointer-events-auto font-medium text-amber-700 motion-safe:animate-pulse" />
              <span class="text-[11px] text-amber-700">deploying…</span>
            </li>
            <DeployedServiceRow
              v-for="service in filteredApps"
              :key="service.service"
              :service="service"
              :env-name="envName"
              :deploying="deploying.has(service.service)"
              :removing="removing.has(service.service)"
              :grid-class="ROW_GRID"
            />
            <li v-for="service in configuredServices" :key="service.name">
              <RouterLink
                :to="{ name: 'service-in-env', params: { envName, serviceName: service.name } }"
                class="block px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 hover:text-blue-700"
              >{{ service.name }}</RouterLink>
            </li>
            <li v-if="servicesWaiting" class="px-3 py-6 text-center" role="status">
              <LoadingValue loading />
            </li>
            <li v-else-if="!configuredServices.length && !filteredApps.length && !pendingRows.length && !jobs.length" class="px-3 py-6 text-center text-xs text-slate-400">
              {{ emptyServicesText }}
            </li>
            <li v-else-if="!filteredApps.length && !pendingRows.length && serviceQuery.trim() && !filteredJobs.length" class="px-3 py-6 text-center text-xs text-slate-400">
              No services match
            </li>
          </ul>
          <div v-if="jobs.length" class="border-t border-slate-100">
            <button
              type="button"
              class="flex w-full items-center gap-2 px-3 py-2 text-left text-sm font-semibold text-slate-800 transition hover:bg-slate-100"
              :aria-expanded="jobsOpen"
              @click="toggleJobs"
            >
              <svg
                class="h-3.5 w-3.5 shrink-0 text-slate-400 transition-transform"
                :class="jobsOpen ? 'rotate-90' : ''"
                viewBox="0 0 20 20"
                fill="currentColor"
                aria-hidden="true"
              >
                <path
                  fill-rule="evenodd"
                  d="M7.21 14.77a.75.75 0 01.02-1.06L11.168 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z"
                  clip-rule="evenodd"
                />
              </svg>
              <span>Jobs ({{ jobs.length }})</span>
            </button>
            <ul v-if="jobsOpen" class="divide-y divide-slate-100 border-t border-slate-100">
              <li
                class="border-b border-slate-100 bg-slate-50/70 py-1 text-[10px] uppercase tracking-wider text-slate-400"
                :class="ROW_GRID"
              >
                <span>Service</span>
                <span>Image tag</span>
                <span class="text-right">Arranger</span>
              </li>
              <DeployedServiceRow
                v-for="service in filteredJobs"
                :key="service.service"
                :service="service"
                :env-name="envName"
                :deploying="deploying.has(service.service)"
                :removing="removing.has(service.service)"
                :grid-class="ROW_GRID"
              />
              <li v-if="!filteredJobs.length" class="px-3 py-4 text-center text-xs text-slate-400">
                No jobs match
              </li>
            </ul>
          </div>
        </section>

        <section v-if="grafanaHref" class="card px-5 py-4">
          <h2 class="text-sm font-semibold text-slate-800">Observability</h2>
          <p class="text-caption mt-0.5">Grafana for this Kubernetes namespace</p>
          <div class="mt-3 flex flex-wrap gap-2">
            <a
              :href="grafanaHref"
              title="Grafana dashboard of this Kubernetes namespace"
              target="_blank"
              rel="noreferrer"
              class="rounded-md bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-200"
            >
              k8s namespace ↗
            </a>
          </div>
        </section>
        </div>

        <div
          class="relative hidden h-full w-full cursor-col-resize lg:block"
          role="separator"
          aria-orientation="vertical"
          tabindex="0"
          :aria-valuenow="Math.round(leftPercent)"
          :aria-valuemin="SPLIT_MIN"
          :aria-valuemax="SPLIT_MAX"
          @keydown.left.prevent="nudgeSplit(-SPLIT_STEP)"
          @keydown.right.prevent="nudgeSplit(SPLIT_STEP)"
          aria-label="Resize services and operations"
          title="Drag to resize. Double-click to reset."
          @pointerdown="startSplitResize"
          @dblclick="resetSplit"
        >
          <div
            class="absolute inset-y-0 left-1/2 w-1.5 -translate-x-1/2 hover:bg-blue-200"
            :class="resizing ? 'bg-blue-300' : ''"
          />
        </div>

        <div class="min-w-0 space-y-3">
          <OperationList
            title="Operations in this environment"
            subtitle="Terraform for this tenant is in the sidebar."
            :empty-text="envEmptyText"
            :loading="store.loading.environment"
            :operations="listedOperations"
            :highlight-id="focusId"
            :detail="store.operationDetail"
            :show-environment="false"
            @open="store.openOperation"
            @close-detail="store.closeOperation"
          >
            <template #under-heading>
              <div class="mt-3 flex flex-col items-start gap-2">
                <DaysWindow :model-value="envDays" @update:model-value="applyDays" />
                <OpsStatusChips :model-value="envStatus" @update:model-value="applyStatus" />
                <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
                  <button
                    v-for="option in KIND_OPTIONS"
                    :key="option.id"
                    type="button"
                    class="rounded-md px-3 py-1.5 transition"
                    :class="isOpsFilterSelected(envKind, option.id) ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
                    :aria-pressed="isOpsFilterSelected(envKind, option.id)"
                    @click="applyKind(option.id)"
                  >
                    {{ option.label }}
                  </button>
                </div>
              </div>
            </template>
          </OperationList>
          <div v-if="allOperations.length" class="flex flex-wrap items-center justify-end gap-3">
            <span class="text-xs text-slate-400">{{ rangeLabel }}</span>
            <OpsPager :page="opsPage" :page-count="opsPageCount" @go="goToPage" />
          </div>
        </div>
      </div>

      <p v-if="store.errors.environment" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.environment }}
      </p>
      </template>
    </div>
  </div>
</template>

<script setup>
import DaysWindow from "@/components/DaysWindow.vue";
import OpsStatusChips from "@/components/OpsStatusChips.vue";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { useCardOperation } from "@/composables/useCardOperation";
import CardStatus from "@/components/CardStatus.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import NotFoundCard from "@/components/NotFoundCard.vue";
import PagePath from "@/components/PagePath.vue";
import { presence } from "@/utils/notFound";
import { SPLIT_MAX, SPLIT_MIN, useColumnSplit } from "@/composables/useColumnSplit";
import DeployedServiceRow from "@/components/DeployedServiceRow.vue";
import { deployingServices, pendingServices, removingServices } from "@/utils/standChange";
import CopyName from "@/components/CopyName.vue";
import OperationList from "@/components/OperationList.vue";
import OpsPager from "@/components/OpsPager.vue";
import CodebuildPills from "@/components/CodebuildPills.vue";
import VacantBadge from "@/components/VacantBadge.vue";
import ReleaseSlotBadge from "@/components/ReleaseSlotBadge.vue";
import { releaseSlot } from "@/utils/releaseSlot";
import { emptyOpsText, parseOpsDays, opsDaysParam } from "@/utils/opsDays";
import { standStatusMoment } from "@/utils/cardStatus";
import { claimLine } from "@/utils/standClaim";
import { isOpsFilterSelected, opsStatusQuery, parseOpsKindFilter, parseOpsStatusFilter, toggleOpsKind } from "@/utils/opsFilters";
import {
  environmentIsVacant,
  environmentStandStatus,
  environmentOwner,
  vacantTtlDays,
  extraLabels,
  formatDuration,
  formatTime,
  isProbablyStalled,
  operationTitle,
  relativeTime,
} from "@/utils/format";
import { grafanaK8sNamespaceUrl } from "@/utils/grafana";
import { environmentCrumbs } from "@/utils/pagePath";
import {
  standDotTitle,
  standFailureSpansSeveralOperations,
} from "@/utils/standLamp";

/** Header and rows share one track list, so the columns cannot drift apart. */
const ROW_GRID = "grid grid-cols-[minmax(8.5rem,13rem)_minmax(0,1fr)_auto] gap-x-2 px-3";

const ENV_SPLIT_KEY = "arranger-view.env-split";

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();
const serviceQuery = ref("");
const opsPage = ref(1);
const SPLIT_STEP = 2;
const { splitEl, resizing, splitStyle, leftPercent, startSplitResize, resetSplit, nudgeSplit } =
  useColumnSplit(ENV_SPLIT_KEY);

const KIND_OPTIONS = [
  { id: "all", label: "All types" },
  { id: "k8s", label: "k8s" },
  { id: "manual", label: "Manual" },
  { id: "test", label: "Tests" },
  { id: "tool", label: "Tools" },
];

const envName = computed(() => route.params.envName);
const envDays = computed(() => parseOpsDays(route.query.days));
const envStatus = computed(() => parseOpsStatusFilter(route.query.status));
const envEmptyText = computed(() =>
  emptyOpsText(envDays.value, {
    filtered: envKind.value !== "all" || envStatus.value !== "all",
    allTimeEmpty: "No operations recorded for this environment",
  })
);
const envKind = computed(() => {
  const parsed = parseOpsKindFilter(route.query.kind);
  if (!parsed || parsed === "all") return "all";
  const kept = parsed.split(",").filter((id) => KIND_OPTIONS.some((option) => option.id === id));
  if (!kept.length) return "all";
  return kept.join(",");
});
const environment = computed(() => store.environmentByName(envName.value));
const crumbs = computed(() =>
  environmentCrumbs({ tenant: environment.value?.tenant, envName: envName.value })
);
const subject = computed(() =>
  presence({
    ready: !store.loading.init && !store.loading.environment,
    found:
      Boolean(environment.value) ||
      store.deployedServices(envName.value).length > 0 ||
      store.operationsForEnvironment(envName.value).length > 0,
  })
);
const grafanaTenant = computed(() =>
  store.tenants.find((row) => row.name === environment.value?.tenant)
);
const grafanaHref = computed(() =>
  grafanaK8sNamespaceUrl({
    cluster: grafanaTenant.value?.cluster_name,
    clusterType: grafanaTenant.value?.cluster_type,
    namespace: envName.value,
  })
);
const owner = computed(() => environmentOwner(environment.value || {}));
const labels = computed(() => extraLabels(environment.value));
const claim = computed(() =>
  claimLine({ labels: environment.value?.labels, owner: owner.value.name, relative: relativeTime })
);
const slot = computed(() => releaseSlot(environment.value));
const lastOp = computed(() => environment.value?.last_operation || null);
const standStatus = computed(() =>
  environmentStandStatus(environment.value || { name: envName.value }, store)
);
const standTitle = computed(() =>
  standDotTitle(environment.value || { name: envName.value }, standStatus.value)
);
const standMoment = computed(() =>
  standStatusMoment(environment.value || { name: envName.value }, standStatus.value, store.redServices)
);
const standAgo = computed(() => (standMoment.value.iso ? relativeTime(standMoment.value.iso) : ""));
const failureSpansSeveral = computed(() =>
  standFailureSpansSeveralOperations(
    environment.value || { name: envName.value },
    standStatus.value,
    store.redServices
  )
);
const apps = computed(() => store.deployedApps(envName.value));
const jobs = computed(() => store.deployedJobs(envName.value));
/** Every service and job this stand lists, which an `all-services` run marks as a whole. */
const listedNames = computed(() => [...apps.value, ...jobs.value].map((service) => service.service));
/** Services this stand's running apply is rolling out right now; they pulse in the list. */
const deploying = computed(() =>
  deployingServices(
    store.environments.find((env) => env.name === envName.value),
    Date.now(),
    listedNames.value
  )
);

/**
 * New services of the running apply: not in the list yet, so they get a row of
 * their own until the cluster reports them. Only once the list is loaded, or
 * every service would look new.
 */
const pendingRows = computed(() => {
  if (k8sStateError.value || !(envName.value in store.k8sStateByEnv)) return [];
  const listed = new Set([...apps.value, ...jobs.value].map((service) => service.service));
  const query = serviceQuery.value.trim().toLowerCase();
  return pendingServices(
    store.environments.find((env) => env.name === envName.value),
    listed
  ).filter((name) => !query || name.toLowerCase().includes(query));
});

/** Services this stand's running delete is removing; they pulse grey and struck through. */
const removing = computed(() =>
  removingServices(
    store.environments.find((env) => env.name === envName.value),
    Date.now(),
    listedNames.value
  )
);
const jobsExpanded = ref(false);
const jobsUserClosed = ref(false);
const k8sStateError = computed(() => store.k8sStateErrors[envName.value] || null);
const servicesWaiting = computed(
  () => store.snapshotsEnabled && !k8sStateError.value && !(envName.value in store.k8sStateByEnv)
);
const configuredServices = computed(() => {
  if (store.snapshotsEnabled) return [];
  const query = serviceQuery.value.trim().toLowerCase();
  return store.servicesForEnvironment(envName.value).filter((service) => service.name.toLowerCase().includes(query));
});
const appCount = computed(() => {
  const snapshot = store.liveK8sStateByEnv[envName.value];
  if (!snapshot) return null;
  return apps.value.length;
});
const feedHere = computed(() => store.envFeedEnv === envName.value);
const allOperations = computed(() => (feedHere.value ? store.envFeed : []));
const feedTotal = computed(() => (feedHere.value ? store.envFeedTotal || 0 : 0));
const opsPageCount = computed(() =>
  Math.max(1, Math.ceil(feedTotal.value / store.opsPageSize))
);
const pagedOperations = computed(() => allOperations.value);
const { focusId, listed: listedOperations, operationTo } = useCardOperation(route, store, pagedOperations);
const failureTo = computed(() => operationTo(standMoment.value.operationId, standMoment.value.iso));
const rangeLabel = computed(() => {
  if (!feedTotal.value) return "0 shown";
  const from = (opsPage.value - 1) * store.opsPageSize + 1;
  const to = from + pagedOperations.value.length - 1;
  return `${from}–${to} of ${feedTotal.value.toLocaleString()}`;
});

const filteredApps = computed(() => {
  const query = serviceQuery.value.trim().toLowerCase();
  if (!query) return apps.value;
  return apps.value.filter((service) => service.service.toLowerCase().includes(query));
});

const filteredJobs = computed(() => {
  const query = serviceQuery.value.trim().toLowerCase();
  if (!query) return jobs.value;
  return jobs.value.filter((service) => service.service.toLowerCase().includes(query));
});

const jobsOpen = computed(() => {
  if (jobsUserClosed.value) return false;
  return jobsExpanded.value || (Boolean(serviceQuery.value.trim()) && filteredJobs.value.length > 0);
});

function toggleJobs() {
  if (jobsOpen.value) {
    jobsUserClosed.value = true;
    jobsExpanded.value = false;
    return;
  }
  jobsUserClosed.value = false;
  jobsExpanded.value = true;
}

watch(envName, () => {
  jobsExpanded.value = false;
  jobsUserClosed.value = false;
});

const emptyServicesText = computed(() => {
  if (k8sStateError.value) return "Could not load what is deployed here";
  if (serviceQuery.value.trim()) return "No services match";
  return store.snapshotsEnabled ? "Nothing deployed here" : "No services configured";
});

function goToPage(page) {
  store.closeOperation();
  opsPage.value = Math.min(Math.max(1, page), opsPageCount.value);
}

function applyDays(days) {
  router.replace({
    query: { ...route.query, days: opsDaysParam(days) },
  });
}

function applyKind(kind) {
  const next = toggleOpsKind(envKind.value, kind);
  const query = { ...route.query };
  if (next === "all") delete query.kind;
  else query.kind = next;
  store.closeOperation();
  router.replace({ query });
}

function applyStatus(status) {
  store.closeOperation();
  router.replace({ query: opsStatusQuery(route.query, status) });
}

function loadShell() {
  return store.loadEnvironment(envName.value, { days: envDays.value, ops: false });
}

function loadFeed([name, days, kind, status, page], previous) {
  const windowChanged =
    previous &&
    (previous[0] !== name || previous[1] !== days || previous[2] !== kind || previous[3] !== status);
  if (windowChanged && page !== 1) {
    store.closeOperation();
    opsPage.value = 1;
    return;
  }
  if (windowChanged) store.closeOperation();
  return store.loadEnvironmentFeed({
    envName: name,
    days,
    kind,
    status,
    page,
  });
}

watch(envName, loadShell, { immediate: true });
watch([envName, envDays, envKind, envStatus, opsPage], loadFeed, { immediate: true });
watch(opsPageCount, (count) => {
  if (opsPage.value > count) opsPage.value = count;
});
</script>
