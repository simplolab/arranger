<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <PagePath :crumbs="crumbs" />

      <p v-if="store.errors.stackTenant" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.stackTenant }}
      </p>
      <NotFoundCard v-else-if="subject === 'missing'" :name="tenantName" />

      <template v-if="subject !== 'missing' && ready">
        <header class="card px-5 py-5">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="min-w-0 flex-1">
              <h1 class="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-heading-md">
                <CopyName :value="tenantName" class="shrink-0" />
                <CardStatus :status="moment.status" :ago="momentAgo" :title="momentTitle" :to="failureTo" />
              </h1>
              <p v-if="description" class="mt-2 max-w-3xl text-sm text-slate-600">{{ description }}</p>
              <div class="mt-3 flex flex-wrap items-center gap-1.5">
                <span class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                  {{ stacks.length }} {{ stacks.length === 1 ? "stack" : "stacks" }}
                </span>
                <span
                  v-for="category in categories"
                  :key="category.name"
                  class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600"
                >{{ category.name }} {{ category.count }}</span>
                <span
                  v-for="provider in providers"
                  :key="provider"
                  class="rounded-md bg-violet-50 px-2 py-0.5 text-[11px] font-medium text-violet-700"
                >{{ provider }}</span>
              </div>
            </div>
            <div class="space-y-3 text-right text-xs text-slate-500">
              <div v-if="rollup.failing">
                <div>Failing</div>
                <div class="mt-1 text-[13px] font-semibold text-red-600">{{ rollup.failing }}</div>
              </div>
              <div v-if="driftCount">
                <div>Drift</div>
                <div class="mt-1 text-[13px] font-semibold text-amber-700">{{ driftCount }}</div>
              </div>
              <div>
                <div>Last apply</div>
                <div class="mt-1 text-[13px] font-medium text-slate-700" :title="lastApplyTitle">
                  {{ lastApplyText || "Never" }}
                </div>
              </div>
            </div>
          </div>
        </header>

        <div
          ref="splitEl"
          class="page-columns grid gap-5"
          :class="{ 'select-none': resizing }"
          :style="splitStyle"
        >
        <div class="min-w-0 space-y-5">
        <section class="card px-5 py-4">
          <h2 class="text-sm font-semibold text-slate-800">
            Stacks
            <span class="ml-1 text-xs font-normal text-slate-400">{{ stacks.length }}</span>
          </h2>
          <p v-if="!stacks.length" class="mt-3 text-xs text-slate-400">No stacks are deployed in this tenant.</p>
          <div v-else class="mt-3 space-y-0.5">
            <RouterLink
              v-for="stack in stacks"
              :key="stack.id"
              :to="stackTo(stack.id)"
              class="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg px-2 py-1.5 text-xs transition hover:bg-slate-100"
              :class="lampOf(stack) === 'failed' ? 'text-red-700' : 'text-slate-700'"
              :title="stack.description || stack.id"
            >
              <SidebarGlyph name="stack" :class="glyphClass(lampOf(stack))" :title="stackLampTitle(lampOf(stack))" />
              <span class="font-medium">{{ stack.id }}</span>
              <span
                v-if="stack.category"
                class="rounded-md bg-slate-100 px-1.5 py-px text-[10px] font-medium text-slate-600"
              >{{ stack.category }}</span>
              <span
                v-if="stack.provider_kind"
                class="rounded-md bg-violet-50 px-1.5 py-px text-[10px] font-medium text-violet-700"
              >{{ stack.provider_kind }}</span>
              <DriftBadge
                v-for="badge in driftBadgesOf(stack.id)"
                :key="badge.kind"
                :badge="badge"
                compact
                class="shrink-0"
              />
              <span
                v-if="stack.description"
                class="min-w-0 max-w-[40ch] truncate text-[11px] text-slate-400"
              >{{ stack.description }}</span>
              <span
                v-if="applyOf(stack).text"
                class="ml-auto shrink-0 whitespace-nowrap text-[11px] tabular-nums"
                :class="applyOf(stack).failed ? 'font-semibold text-red-600' : lampOf(stack) === 'running' ? 'font-semibold text-amber-700' : 'text-slate-400'"
                :title="applyOf(stack).title"
              >{{ applyOf(stack).text }}</span>
            </RouterLink>
          </div>
        </section>

        <section v-if="lines.length" class="card px-5 py-4">
          <h2 class="text-sm font-semibold text-slate-800">Addresses and versions</h2>
          <dl class="mt-3 space-y-1">
            <div v-for="row in lines" :key="row.key" class="flex items-baseline gap-2">
              <dt class="w-36 shrink-0 text-[10px] uppercase tracking-wider text-slate-400">{{ row.label }}</dt>
              <dd class="min-w-0 break-all font-mono text-[12px] text-slate-700">{{ row.value }}</dd>
            </div>
          </dl>
          <RouterLink :to="catalogTo" class="mt-3 inline-block text-[11px] text-sky-800 hover:underline">
            Secrets and the rest in Catalog
          </RouterLink>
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
          aria-label="Resize stacks and operations"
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
            title="Operations in this tenant"
            subtitle="Deploys and destroys of every stack here. Newest first"
            :empty-text="emptyText"
            :loading="store.loading.stackTenant"
            :operations="listedOperations"
            :highlight-id="focusId"
            :detail="store.operationDetail"
            @open="store.openOperation"
            @close-detail="store.closeOperation"
          >
            <template #under-heading>
              <div class="mt-3 flex flex-col items-start gap-2">
                <DaysWindow :model-value="tenantDays" @update:model-value="applyDays" />
                <OpsStatusChips :model-value="tenantStatus" @update:model-value="applyStatus" />
                <RouterLink :to="journalTo" class="text-[11px] text-sky-800 hover:underline">
                  Open in Operations
                </RouterLink>
              </div>
            </template>
          </OperationList>
          <div v-if="store.stackTenantOperations.length" class="flex flex-wrap items-center justify-end gap-3">
            <span class="text-xs text-slate-400">{{ rangeLabel }}</span>
            <OpsPager :page="opsPage" :page-count="opsPageCount" @go="goToPage" />
          </div>
        </div>
        </div>
      </template>

      <p v-else-if="subject !== 'missing'" class="card px-5 py-10 text-center" role="status">
        <LoadingValue loading />
      </p>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { useCardOperation } from "@/composables/useCardOperation";
import { SPLIT_MAX, SPLIT_MIN, useColumnSplit } from "@/composables/useColumnSplit";
import CardStatus from "@/components/CardStatus.vue";
import CopyName from "@/components/CopyName.vue";
import DaysWindow from "@/components/DaysWindow.vue";
import OpsStatusChips from "@/components/OpsStatusChips.vue";
import DriftBadge from "@/components/DriftBadge.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import NotFoundCard from "@/components/NotFoundCard.vue";
import OperationList from "@/components/OperationList.vue";
import OpsPager from "@/components/OpsPager.vue";
import PagePath from "@/components/PagePath.vue";
import SidebarGlyph from "@/components/SidebarGlyph.vue";
import { stackTenantStatusMoment } from "@/utils/cardStatus";
import { driftBadges, formatTime, relativeTime, stackLamp, stackLampTitle } from "@/utils/format";
import { presence } from "@/utils/notFound";
import { emptyOpsText, opsDaysParam, parseOpsDays, withDays } from "@/utils/opsDays";
import { opsStatusQuery, parseOpsStatusFilter } from "@/utils/opsFilters";
import { stackTenantCrumbs } from "@/utils/pagePath";
import { stackApplyLabel } from "@/utils/sidebarServiceApply";
import { stackPageTo } from "@/utils/stackPage";
import { tenantDirectoryLines } from "@/utils/tenantDirectory";
import { tenantRollup } from "@/utils/tenantRollup";

const TENANT_STACKS_SPLIT_KEY = "arranger-view.tenant-stacks-split";
const SPLIT_STEP = 2;

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();
const { splitEl, resizing, splitStyle, leftPercent, startSplitResize, resetSplit, nudgeSplit } =
  useColumnSplit(TENANT_STACKS_SPLIT_KEY);

const opsPage = ref(1);

const tenantName = computed(() => route.params.tenant);
const tenantDays = computed(() => parseOpsDays(route.query.days));
const tenantStatus = computed(() => parseOpsStatusFilter(route.query.status));
const emptyText = computed(() =>
  emptyOpsText(tenantDays.value, { filtered: tenantStatus.value !== "all" })
);
const crumbs = computed(() => stackTenantCrumbs({ tenant: tenantName.value }));

const tenantRow = computed(() => store.tenants.find((row) => row.name === tenantName.value) || null);
const description = computed(() => String(tenantRow.value?.description || "").trim());
const lines = computed(() => tenantDirectoryLines(tenantRow.value));

const stacks = computed(() =>
  store.terraformStacks
    .filter((stack) => stack.is_active !== false)
    .filter((stack) => (stack.deployed_in_tenants || []).includes(tenantName.value))
    .slice()
    .sort((a, b) => String(a.id).localeCompare(String(b.id), undefined, { numeric: true, sensitivity: "base" }))
);

const catalogReady = computed(() => !store.loading.init || store.terraformStacks.length > 0);
const ready = computed(() => !store.loading.stackTenant);
const subject = computed(() =>
  presence({
    ready: catalogReady.value && !store.loading.stackTenant,
    found:
      Boolean(tenantRow.value) ||
      stacks.value.length > 0 ||
      store.stackTenantOperations.length > 0,
  })
);

function lampOf(stack) {
  return stackLamp(stack, tenantName.value);
}

function operationOf(stack) {
  return stack?.last_by_tenant?.[tenantName.value]?.last_mutating_operation || null;
}

function applyOf(stack) {
  return stackApplyLabel(operationOf(stack), relativeTime, formatTime, lampOf(stack));
}

function driftBadgesOf(stackId) {
  return driftBadges(store.driftForStack(tenantName.value, stackId));
}

function glyphClass(lamp) {
  if (lamp === "failed") return "text-red-500";
  if (lamp === "running") return "text-amber-500";
  if (lamp === "ok") return "text-emerald-500";
  return "text-slate-400";
}

const rollup = computed(() => tenantRollup(stacks.value.map(lampOf)));
const moment = computed(() =>
  stackTenantStatusMoment(stacks.value.map((stack) => ({ lamp: lampOf(stack), operation: operationOf(stack) })))
);
const momentAgo = computed(() => (moment.value.iso ? relativeTime(moment.value.iso) : ""));
const momentTitle = computed(() => {
  const told = {
    ok: "Every stack in this tenant is green",
    failed: "A stack in this tenant failed",
    running: "A stack in this tenant is running",
    idle: "No stack in this tenant has a recorded change",
  }[moment.value.status];
  return moment.value.iso ? `${told} · ${formatTime(moment.value.iso)}` : told;
});

const driftCount = computed(
  () => stacks.value.filter((stack) => driftBadgesOf(stack.id).length > 0).length
);

const categories = computed(() => {
  const counts = new Map();
  for (const stack of stacks.value) {
    if (!stack.category) continue;
    counts.set(stack.category, (counts.get(stack.category) || 0) + 1);
  }
  return [...counts.entries()]
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
});
/** Provider kinds the category chips do not already say. */
const providers = computed(() => {
  const said = new Set(categories.value.map((category) => category.name));
  return [...new Set(stacks.value.map((stack) => stack.provider_kind).filter(Boolean))]
    .filter((kind) => !said.has(kind))
    .sort();
});

const lastApply = computed(() => {
  let newest = null;
  for (const stack of stacks.value) {
    const op = operationOf(stack);
    const iso = op?.finished_at || op?.occurred_at;
    if (iso && (!newest || Date.parse(iso) > Date.parse(newest))) newest = iso;
  }
  return newest;
});
const lastApplyText = computed(() => (lastApply.value ? relativeTime(lastApply.value) : ""));
const lastApplyTitle = computed(() => (lastApply.value ? formatTime(lastApply.value) : ""));

function stackTo(stackId) {
  return withDays(stackPageTo(tenantName.value, stackId), tenantDays.value);
}

const catalogTo = computed(() => ({ name: "catalog", query: { tab: "tenants", tenant: tenantName.value } }));
const journalTo = computed(() => ({
  name: "operations",
  query: opsStatusQuery(
    { tenant: tenantName.value, kind: "terraform", days: opsDaysParam(tenantDays.value) },
    tenantStatus.value
  ),
}));

const opsPageCount = computed(() =>
  Math.max(1, Math.ceil(store.stackTenantOperations.length / store.opsPageSize))
);
const pagedOperations = computed(() => {
  const start = (opsPage.value - 1) * store.opsPageSize;
  return store.stackTenantOperations.slice(start, start + store.opsPageSize);
});
const { focusId, listed: listedOperations, operationTo } = useCardOperation(route, store, pagedOperations);
const failureTo = computed(() =>
  moment.value.status === "failed" ? operationTo(moment.value.operationId, moment.value.iso) : null
);
const rangeLabel = computed(() => {
  if (!store.stackTenantOperations.length) return "0 shown";
  const from = (opsPage.value - 1) * store.opsPageSize + 1;
  const to = from + pagedOperations.value.length - 1;
  return `${from}–${to} of ${store.stackTenantOperations.length}`;
});

function goToPage(page) {
  store.closeOperation();
  opsPage.value = Math.min(Math.max(1, page), opsPageCount.value);
}

function applyDays(days) {
  router.replace({ query: { ...route.query, days: opsDaysParam(days) } });
}

function applyStatus(status) {
  store.closeOperation();
  router.replace({ query: opsStatusQuery(route.query, status) });
}

async function load() {
  store.closeOperation();
  opsPage.value = 1;
  await store.selectStackTenant(tenantName.value, { days: tenantDays.value, status: tenantStatus.value });
}

watch([tenantName, tenantDays, tenantStatus], load, { immediate: true });
watch(opsPageCount, (count) => {
  if (opsPage.value > count) opsPage.value = count;
});
</script>
