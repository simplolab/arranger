<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <PagePath :crumbs="crumbs" />

      <p v-if="store.errors.ansibleInventory" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.ansibleInventory }}
      </p>
      <NotFoundCard v-else-if="subject === 'missing'" :name="inventoryName" />

      <template v-if="subject !== 'missing' && inventory">
        <header class="card px-5 py-5">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="min-w-0 flex-1">
              <h1 class="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-heading-md">
                <CopyName :value="inventory.name" class="shrink-0" />
                <CardStatus :status="groupMoment.status" :ago="groupAgo" :title="groupTitle" :to="failureTo" />
              </h1>
              <p v-if="inventory.description" class="mt-2 max-w-3xl text-sm text-slate-600">
                {{ inventory.description }}
              </p>
              <div
                v-if="inventory.groups?.length"
                class="mt-3 inline-block max-w-full rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2"
              >
                <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Groups</div>
                <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <span
                    v-for="group in inventory.groups"
                    :key="group"
                    class="rounded border border-slate-300 bg-white px-1.5 py-px font-mono text-[11px] font-semibold leading-4 text-slate-800"
                  >{{ group }}</span>
                </div>
              </div>
              <div class="mt-3 flex flex-wrap items-center gap-1.5">
                <span
                  v-if="inventory.hosts.length || !inventory.dynamic"
                  class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600"
                >
                  {{ nodeCount }}
                </span>
                <span
                  v-if="inventory.dynamic"
                  class="rounded-md bg-violet-50 px-2 py-0.5 text-[11px] font-medium text-violet-700"
                  title="Hosts come from NetBox, not from the inventory file"
                >netbox</span>
              </div>
            </div>
            <div class="space-y-3 text-right text-xs text-slate-500">
              <div>
                <div>Last apply</div>
                <div
                  class="mt-1 text-[13px] font-medium"
                  :class="applyClass"
                  :title="apply.title"
                >{{ apply.text || "Never" }}</div>
              </div>
              <div v-if="inventory.last_synced_at" :title="syncTitle">
                <div>Catalog synced</div>
                <div class="mt-1 text-[13px] font-medium text-slate-700">{{ relativeTime(inventory.last_synced_at) }}</div>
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
        <section class="card min-w-0 self-start px-5 py-4">
          <h2 class="text-sm font-semibold text-slate-800">
            Nodes
            <span class="ml-1 text-xs font-normal text-slate-400">{{ inventory.hosts.length }}</span>
          </h2>
          <p v-if="!inventory.hosts.length" class="mt-3 text-xs text-slate-400">
            {{ inventory.dynamic ? "The nodes come from NetBox, so the catalog lists none." : "No nodes in the catalog." }}
          </p>
          <div v-else class="mt-3">
            <div
              class="border-b border-slate-100 py-1 text-[10px] uppercase tracking-wider text-slate-400"
              :class="NODE_GRID"
            >
              <span>Node</span>
              <span>Address</span>
              <span>Groups</span>
              <span class="text-right">Converged</span>
            </div>
            <div class="mt-0.5 space-y-0.5">
              <RouterLink
                v-for="host in inventory.hosts"
                :key="host.name"
                :to="hostTo(host.name)"
                class="rounded-lg py-1.5 text-xs transition hover:bg-slate-100"
                :class="[NODE_GRID, host.status === 'failed' ? 'text-red-700' : 'text-slate-700']"
                :title="hostTitle(host)"
              >
                <span class="flex min-w-0 items-center gap-2">
                  <SidebarGlyph
                    name="server"
                    :class="nodeIconClass(host.status)"
                  />
                  <span class="truncate font-medium">{{ host.name }}</span>
                </span>
                <span class="truncate font-mono text-[11px] text-slate-500">{{ hostAddressLabel(host) }}</span>
                <span class="flex min-w-0 flex-wrap gap-1">
                  <span
                    v-for="group in host.groups || []"
                    :key="group"
                    class="rounded-md bg-slate-100 px-1.5 py-px text-[10px] font-medium text-slate-600"
                  >{{ group }}</span>
                </span>
                <span
                  class="justify-self-end whitespace-nowrap text-right text-[11px] tabular-nums"
                  :class="convergeTextClass(host.status)"
                  :title="hostConverge(host).title"
                >{{ hostConverge(host).text }}</span>
              </RouterLink>
            </div>
          </div>
        </section>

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
            title="Operations on this inventory"
            subtitle="Every Ansible run against it, runs limited to one node included. Newest first"
            :empty-text="emptyText"
            :loading="store.loading.ansibleInventory"
            :operations="listedOperations"
            :highlight-id="focusId"
            :detail="store.operationDetail"
            @open="store.openOperation"
            @close-detail="store.closeOperation"
          >
            <template #under-heading>
              <div class="mt-3 flex flex-col items-start gap-2">
                <DaysWindow :model-value="inventoryDays" @update:model-value="applyDays" />
                <OpsStatusChips :model-value="inventoryStatus" @update:model-value="applyStatus" />
                <RouterLink :to="journalTo" class="text-[11px] text-sky-800 hover:underline">
                  Open in Operations
                </RouterLink>
              </div>
            </template>
          </OperationList>
          <div v-if="store.ansibleInventoryOperations.length" class="flex flex-wrap items-center justify-end gap-3">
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
import SidebarGlyph from "@/components/SidebarGlyph.vue";
import {
  ansibleHostPageTo,
  findAnsibleInventory,
  hostAddressLabel,
  hostConvergeLabel,
  hostTitle,
  inventoryApplyLabel,
  inventoryLampTitle,
  inventoryStatusMoment,
} from "@/utils/ansibleInventory";
import { opsStatusQuery, parseOpsStatusFilter, sidebarInventoryQuery } from "@/utils/opsFilters";
import { formatTime, relativeTime } from "@/utils/format";
import { presence } from "@/utils/notFound";
import { ansibleCrumbs } from "@/utils/pagePath";
import { emptyOpsText, opsDaysParam, parseOpsDays, withDays } from "@/utils/opsDays";

const NODE_GRID =
  "grid grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)_10rem] items-center gap-x-2 px-2";
const INVENTORY_SPLIT_KEY = "arranger-view.inventory-split";
const SPLIT_STEP = 2;

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();
const { splitEl, resizing, splitStyle, leftPercent, startSplitResize, resetSplit, nudgeSplit } =
  useColumnSplit(INVENTORY_SPLIT_KEY);

const opsPage = ref(1);

const inventoryName = computed(() => route.params.inventory);
const inventoryDays = computed(() => parseOpsDays(route.query.days));
const inventoryStatus = computed(() => parseOpsStatusFilter(route.query.status));
const emptyText = computed(() =>
  emptyOpsText(inventoryDays.value, { filtered: inventoryStatus.value !== "all" })
);
const crumbs = computed(() => ansibleCrumbs({ inventory: inventoryName.value }, route));

const inventory = computed(() => findAnsibleInventory(store.ansibleInventories, inventoryName.value));
const catalogReady = computed(() => !store.loading.init || store.ansibleInventories.length > 0);
const subject = computed(() =>
  presence({
    ready: catalogReady.value && !store.loading.ansibleInventory,
    found: Boolean(inventory.value) || store.ansibleInventoryOperations.length > 0,
  })
);

const groupMoment = computed(() => inventoryStatusMoment(inventory.value));
const groupAgo = computed(() => (groupMoment.value.iso ? relativeTime(groupMoment.value.iso) : ""));
const groupTitle = computed(() => {
  const told = inventoryLampTitle(groupMoment.value.status);
  return groupMoment.value.iso ? `${told} · ${formatTime(groupMoment.value.iso)}` : told;
});
const nodeCount = computed(() => {
  const count = inventory.value?.hosts.length || 0;
  if (!count) return inventory.value?.dynamic ? "from NetBox" : "no nodes";
  return `${count} ${count === 1 ? "node" : "nodes"}`;
});
const apply = computed(() => inventoryApplyLabel(inventory.value, relativeTime, formatTime));
const applyClass = computed(() => {
  if (apply.value.status === "failed") return "font-semibold text-red-600";
  if (apply.value.status === "running") return "font-semibold text-amber-700";
  return apply.value.text ? "text-slate-700" : "text-slate-400";
});
const syncTitle = computed(() => {
  const first = inventory.value?.first_seen_at;
  const synced = inventory.value?.last_synced_at;
  return [first && `First seen ${formatTime(first)}`, synced && `Last synced ${formatTime(synced)}`]
    .filter(Boolean)
    .join(" · ");
});

const journalTo = computed(() => ({
  name: "operations",
  query: opsStatusQuery(
    { ...sidebarInventoryQuery(inventoryName.value), days: opsDaysParam(inventoryDays.value) },
    inventoryStatus.value
  ),
}));

function hostTo(host) {
  return withDays(ansibleHostPageTo(inventoryName.value, host), inventoryDays.value);
}

function hostConverge(host) {
  return hostConvergeLabel(host, relativeTime, formatTime);
}

function nodeIconClass(status) {
  if (status === "failed") return "text-red-500";
  if (status === "running") return "text-amber-500";
  if (status === "ok") return "text-emerald-500";
  return "text-slate-400";
}

function convergeTextClass(status) {
  if (status === "failed") return "font-semibold text-red-600";
  if (status === "running") return "font-semibold text-amber-700";
  return "text-slate-400";
}

const opsPageCount = computed(() =>
  Math.max(1, Math.ceil(store.ansibleInventoryOperations.length / store.opsPageSize))
);
const pagedOperations = computed(() => {
  const start = (opsPage.value - 1) * store.opsPageSize;
  return store.ansibleInventoryOperations.slice(start, start + store.opsPageSize);
});
const { focusId, listed: listedOperations, operationTo } = useCardOperation(route, store, pagedOperations);
const failureTo = computed(() =>
  groupMoment.value.status === "failed" ? operationTo(groupMoment.value.operationId, groupMoment.value.iso) : null
);
const rangeLabel = computed(() => {
  if (!store.ansibleInventoryOperations.length) return "0 shown";
  const from = (opsPage.value - 1) * store.opsPageSize + 1;
  const to = from + pagedOperations.value.length - 1;
  return `${from}–${to} of ${store.ansibleInventoryOperations.length}`;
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
  await store.selectAnsibleInventory(inventoryName.value, {
    days: inventoryDays.value,
    status: inventoryStatus.value,
  });
}

watch([inventoryName, inventoryDays, inventoryStatus], load, { immediate: true });
watch(opsPageCount, (count) => {
  if (opsPage.value > count) opsPage.value = count;
});
</script>
