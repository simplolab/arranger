<template>
  <section class="space-y-3">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <h2 class="text-sm font-semibold text-slate-800">Recent operations</h2>
    </div>
    <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <component
        :is="tile.parts ? 'div' : 'RouterLink'"
        v-for="tile in tiles"
        :key="tile.label"
        :to="tile.parts ? undefined : tile.to"
        class="card px-4 py-3 transition motion-safe:hover:-translate-y-0.5 hover:border-slate-300"
        :title="tile.parts ? undefined : tile.title"
      >
        <div class="text-[10px] uppercase tracking-wider" :class="tile.captionClass">{{ tile.label }}</div>
        <div v-if="tile.parts" class="mt-2 grid grid-cols-2 gap-x-4">
          <RouterLink
            v-for="(part, index) in tile.parts"
            :key="part.label"
            :to="part.to"
            class="min-w-0 rounded-md transition hover:bg-slate-100"
            :class="index === 0 ? 'text-left' : 'text-right'"
            :title="part.title"
          >
            <div class="whitespace-nowrap text-2xl font-semibold tabular-nums leading-none" :class="part.valueClass">
              <LoadingValue :loading="pulseState.loading" :unavailable="pulseState.unavailable" :value="part.value" />
            </div>
            <div class="mt-1.5 whitespace-nowrap text-[11px] leading-none text-slate-500">{{ part.label }}</div>
          </RouterLink>
        </div>
        <div
          v-else
          class="mt-2 text-2xl font-semibold tabular-nums leading-none"
          :class="[tile.valueClass, tile.total !== undefined ? 'grid grid-cols-2 items-baseline' : '']"
        >
          <LoadingValue
            :loading="tile.loading"
            :unavailable="tile.unavailable"
            :value="tile.value"
          />
          <span v-if="tile.total !== undefined" class="text-right">
            <span class="text-[11px] font-normal leading-none text-slate-500">of</span>
            {{ " " }}
            <LoadingValue
              :loading="tile.loading"
              :unavailable="tile.unavailable"
              :value="tile.total"
            />
          </span>
        </div>
      </component>
    </div>
  </section>
</template>

<script setup>
import { computed, watch } from "vue";
import { RouterLink } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import LoadingValue from "@/components/LoadingValue.vue";
import { finishCutQuery } from "@/utils/mutatingCounts";
import { DEFAULT_OPS_DAYS, opsDaysParam } from "@/utils/opsDays";
import { opsPageFilters } from "@/utils/opsPulseFilters";

const store = useCatalogStore();

// The page window and the page filters decide the tiles. "All time" counts
// every operation; the "environments with an operation" tile can only look
// 90 days back. Status and scope stay off this key: each tile is one outcome.
const props = defineProps({
  days: { type: [Number, String], default: DEFAULT_OPS_DAYS },
});
const pulseDays = computed(() => (props.days === "all" ? "all" : Number(props.days) || DEFAULT_OPS_DAYS));

const pageFilters = computed(() =>
  opsPageFilters({
    tenant: store.opsTenantFilter,
    environment: store.opsEnvFilter,
    kind: store.opsKindFilter,
    stack: store.opsStackFilter,
    inventory: store.opsInventoryFilter,
  })
);

watch(
  () =>
    [
      pulseDays.value,
      store.opsTenantFilter,
      store.opsEnvFilter,
      store.opsKindFilter,
      store.opsStackFilter,
      store.opsInventoryFilter,
    ].join("|"),
  () => {
    store.setPulseDays(pulseDays.value);
  },
  { immediate: true }
);

function tileQuery(extra = {}) {
  return { ...pageFilters.value, days: opsDaysParam(store.pulseDays), ...extra };
}

// Days are calendar days in the viewer's timezone, the same buckets the
// statistics page counts in, so "today" means today and not the last 24 hours.

const pulseState = computed(() => store.pulseState);

const tiles = computed(() => {
  const pulse = store.opsPulse;
  const state = pulseState.value;
  const windowHint =
    store.pulseDays === "all" ? "all time" : store.pulseDays === 1 ? "today" : `last ${store.pulseDays}d`;
  const typeNarrows = store.opsKindFilter !== "all" || store.opsStackFilter || store.opsInventoryFilter;
  return [
    {
      label: "Running",
      value: pulse.running,
      loading: !state.runningKnown && !state.unavailable,
      unavailable: !state.runningKnown && state.unavailable,
      title: "Operations in progress right now, excluding jobs that look aborted",
      to: { name: "operations", query: tileQuery({ status: "running" }) },
      captionClass: "text-amber-700",
      valueClass: "text-amber-900",
    },
    {
      label: "Failed",
      captionClass: "text-red-700",
      parts: [
        {
          label: "mutating",
          value: pulse.failed,
          valueClass: "text-red-900",
          title: `Failed mutating operations in the ${windowHint}`,
          to: {
            name: "operations",
            query: { ...pageFilters.value, ...finishCutQuery("failedMutating", store.pulseDays) },
          },
        },
        {
          label: "read-only",
          value: pulse.readOnlyFailed,
          valueClass: "text-slate-700",
          title: `Diffs and generates that did not finish in the ${windowHint}`,
          to: {
            name: "operations",
            query: { ...pageFilters.value, ...finishCutQuery("failedReadOnly", store.pulseDays) },
          },
        },
      ],
    },
    {
      label: "Succeeded",
      captionClass: "text-emerald-700",
      parts: [
        {
          label: "mutating",
          value: pulse.succeeded,
          valueClass: "text-emerald-900",
          title: `Succeeded mutating operations in the ${windowHint}`,
          to: {
            name: "operations",
            query: { ...pageFilters.value, ...finishCutQuery("succeededMutating", store.pulseDays) },
          },
        },
        {
          label: "read-only",
          value: pulse.readOnlySucceeded,
          valueClass: "text-slate-700",
          title: `Diffs and generates that finished in the ${windowHint}`,
          to: {
            name: "operations",
            query: { ...pageFilters.value, ...finishCutQuery("succeededReadOnly", store.pulseDays) },
          },
        },
      ],
    },
    {
      label: "Environments",
      value: pulse.envsActive,
      total: pulse.envsTotal,
      loading: store.loading.init && !pulse.envsTotal,
      title: typeNarrows
        ? `${pulse.envsActive} of ${pulse.envsTotal} environments had an operation in the ${windowHint}. The type filter does not change this tile`
        : `${pulse.envsActive} of ${pulse.envsTotal} environments had an operation in the ${windowHint}`,
      to: { name: "operations", query: tileQuery() },
      captionClass: "text-slate-400",
      valueClass: "text-slate-900",
    },
  ];
});
</script>
