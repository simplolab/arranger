<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <PagePath :crumbs="crumbs" />

      <p v-if="store.errors.ansibleHost" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.ansibleHost }}
      </p>
      <NotFoundCard v-else-if="subject === 'missing'" :name="hostName" />

      <template v-if="subject !== 'missing' && found">
        <header class="card px-5 py-5">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="min-w-0 flex-1">
              <h1 class="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-heading-md">
                <CopyName :value="host.name" class="shrink-0" />
                <CardStatus :status="hostMoment.status" :ago="hostAgo" :title="converge.title" :to="failureTo" />
              </h1>
              <div
                v-if="address"
                class="mt-3 inline-block max-w-full rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2"
              >
                <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Address</div>
                <div class="mt-1.5 flex flex-wrap items-center gap-x-1.5 gap-y-1">
                  <span class="rounded border border-slate-300 bg-white px-1.5 py-px font-mono text-[11px] font-semibold leading-4 text-slate-800">{{ address }}</span>
                  <CopyName :value="address" icon-only />
                </div>
              </div>
              <div class="mt-3 flex flex-wrap items-center gap-1.5">
                <RouterLink
                  :to="inventoryTo"
                  class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 hover:text-blue-700"
                  :title="`Open the inventory ${inventoryName}`"
                >{{ inventoryName }}</RouterLink>
                <span
                  v-for="group in host.groups || []"
                  :key="group"
                  class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600"
                >
                  {{ group }}
                </span>
              </div>
            </div>
            <div class="text-right text-xs text-slate-500">
              <div>Last successful converge</div>
              <div class="mt-1 text-[13px] font-medium text-slate-700" :title="successTitle">
                {{ successText }}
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
        <div class="min-w-0 space-y-5 self-start">
        <section class="card px-5 py-4">
          <h2 class="text-sm font-semibold text-slate-800">Rolled out</h2>
          <p class="mt-0.5 text-xs text-slate-400">By the last successful converge of this node</p>
          <p v-if="!rollout.length" class="mt-3 text-xs text-slate-400">No successful converge recorded.</p>
          <dl v-else class="mt-3 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1.5 text-[12px]">
            <template v-for="row in rollout" :key="row.id">
              <dt class="text-slate-500">{{ row.label }}</dt>
              <dd class="min-w-0 truncate">
                <span v-if="row.note" class="mr-1.5 font-sans text-slate-500">{{ row.note }}</span>
                <a
                  v-if="row.chip && row.href"
                  :href="row.href"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="rounded bg-slate-100 px-1.5 py-px font-mono text-[11px] font-medium leading-4 text-slate-600 hover:underline"
                  :title="row.title || undefined"
                >{{ row.value }}</a>
                <a
                  v-else-if="row.href"
                  :href="row.href"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="font-mono text-slate-700 hover:text-blue-700 hover:underline"
                  :title="row.title || undefined"
                >{{ row.value }}</a>
                <span v-else :class="row.value === 'Not recorded' ? 'font-sans text-slate-400' : 'font-mono text-slate-700'">{{ row.value }}</span>
              </dd>
            </template>
          </dl>
        </section>

        <section class="card px-5 py-4">
          <h2 class="text-sm font-semibold text-slate-800">
            Other nodes in {{ inventoryName }}
            <span class="ml-1 text-xs font-normal text-slate-400">{{ siblings.length }}</span>
          </h2>
          <p v-if="!siblings.length" class="mt-3 text-xs text-slate-400">Only this node.</p>
          <div v-else class="mt-3">
            <div
              class="border-b border-slate-100 py-1 text-[10px] uppercase tracking-wider text-slate-400"
              :class="SIBLING_GRID"
            >
              <span>Node</span>
              <span>Address</span>
            </div>
            <ul class="mt-0.5 space-y-px">
              <li v-for="row in siblings" :key="row.name">
                <RouterLink
                  :to="siblingTo(row.name)"
                  class="rounded-md py-1 font-mono text-[12px] text-slate-700 transition hover:bg-slate-100"
                  :class="SIBLING_GRID"
                >
                  <span class="min-w-0 truncate">{{ row.name }}</span>
                  <span class="min-w-0 truncate text-[11px] text-slate-400">{{ hostAddressLabel(row) }}</span>
                </RouterLink>
              </li>
            </ul>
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
          aria-label="Resize nodes and operations"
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
            title="Operations on this node"
            subtitle="Runs that name this host. A group run is under the inventory. Newest first"
            :empty-text="emptyText"
            :loading="store.loading.ansibleHost"
            :operations="listedOperations"
            :highlight-id="focusId"
            :detail="store.operationDetail"
            @open="store.openOperation"
            @close-detail="store.closeOperation"
          >
            <template #under-heading>
              <div class="mt-3 flex flex-col items-start gap-2">
                <DaysWindow :model-value="hostDays" @update:model-value="applyDays" />
                <OpsStatusChips :model-value="hostStatus" @update:model-value="applyStatus" />
              </div>
            </template>
          </OperationList>
          <div v-if="store.ansibleHostOperations.length" class="flex flex-wrap items-center justify-end gap-3">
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
import LoadingValue from "@/components/LoadingValue.vue";
import CopyName from "@/components/CopyName.vue";
import PagePath from "@/components/PagePath.vue";
import DaysWindow from "@/components/DaysWindow.vue";
import OpsStatusChips from "@/components/OpsStatusChips.vue";
import NotFoundCard from "@/components/NotFoundCard.vue";
import OperationList from "@/components/OperationList.vue";
import OpsPager from "@/components/OpsPager.vue";
import {
  ansibleHostPageTo,
  ansibleInventoryPageTo,
  findAnsibleHost,
  findAnsibleInventory,
  hostAddressLabel,
  hostConvergeLabel,
  hostRolloutRows,
  hostStatusMoment,
  hostSuccessLabel,
} from "@/utils/ansibleInventory";
import { formatTime, relativeTime } from "@/utils/format";
import { presence } from "@/utils/notFound";
import { ansibleCrumbs } from "@/utils/pagePath";
import { emptyOpsText, opsDaysParam, parseOpsDays, withDays } from "@/utils/opsDays";
import { opsStatusQuery, parseOpsStatusFilter } from "@/utils/opsFilters";

const HOST_SPLIT_KEY = "arranger-view.host-split";
const SIBLING_GRID = "grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-center gap-x-2 px-2";
const SPLIT_STEP = 2;

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();
const { splitEl, resizing, splitStyle, leftPercent, startSplitResize, resetSplit, nudgeSplit } =
  useColumnSplit(HOST_SPLIT_KEY);

const opsPage = ref(1);

const inventoryName = computed(() => route.params.inventory);
const hostName = computed(() => route.params.host);
const hostDays = computed(() => parseOpsDays(route.query.days));
const hostStatus = computed(() => parseOpsStatusFilter(route.query.status));
const emptyText = computed(() =>
  emptyOpsText(hostDays.value, { filtered: hostStatus.value !== "all" })
);
const crumbs = computed(() => ansibleCrumbs({ inventory: inventoryName.value, host: hostName.value }, route));

const found = computed(() => findAnsibleHost(store.ansibleInventories, inventoryName.value, hostName.value));
const host = computed(() => found.value?.host || null);
const catalogReady = computed(() => !store.loading.init || store.ansibleInventories.length > 0);
const subject = computed(() =>
  presence({
    ready: catalogReady.value && !store.loading.ansibleHost,
    found: Boolean(found.value) || store.ansibleHostOperations.length > 0,
  })
);

const siblings = computed(() =>
  (findAnsibleInventory(store.ansibleInventories, inventoryName.value)?.hosts || []).filter(
    (row) => row.name !== hostName.value
  )
);

function siblingTo(name) {
  return withDays(ansibleHostPageTo(inventoryName.value, name), hostDays.value);
}

const inventoryTo = computed(() => withDays(ansibleInventoryPageTo(inventoryName.value), hostDays.value));
const address = computed(() => hostAddressLabel(host.value));
const hostMoment = computed(() => hostStatusMoment(host.value));
const hostAgo = computed(() => (hostMoment.value.iso ? relativeTime(hostMoment.value.iso) : ""));
const converge = computed(() => hostConvergeLabel(host.value, relativeTime, formatTime));
const success = computed(() => hostSuccessLabel(host.value, relativeTime, formatTime));
const successText = computed(() => success.value.text || "Never");
const successTitle = computed(() => success.value.title);
const rollout = computed(() => hostRolloutRows(host.value));

const opsPageCount = computed(() =>
  Math.max(1, Math.ceil(store.ansibleHostOperations.length / store.opsPageSize))
);
const pagedOperations = computed(() => {
  const start = (opsPage.value - 1) * store.opsPageSize;
  return store.ansibleHostOperations.slice(start, start + store.opsPageSize);
});
const { focusId, listed: listedOperations, operationTo } = useCardOperation(route, store, pagedOperations);
const failureTo = computed(() =>
  hostMoment.value.status === "failed" ? operationTo(hostMoment.value.operationId, hostMoment.value.iso) : null
);
const rangeLabel = computed(() => {
  if (!store.ansibleHostOperations.length) return "0 shown";
  const from = (opsPage.value - 1) * store.opsPageSize + 1;
  const to = from + pagedOperations.value.length - 1;
  return `${from}–${to} of ${store.ansibleHostOperations.length}`;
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
  await store.selectAnsibleHost(inventoryName.value, hostName.value, {
    days: hostDays.value,
    status: hostStatus.value,
  });
}

watch([inventoryName, hostName, hostDays, hostStatus], load, { immediate: true });
watch(opsPageCount, (count) => {
  if (opsPage.value > count) opsPage.value = count;
});
</script>
