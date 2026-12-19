<template>
  <div class="space-y-6">
        <section class="card px-5 py-5">
          <div class="flex flex-wrap items-baseline justify-between gap-3">
            <h2 class="text-sm font-semibold text-slate-800">Inventory over time <InfoTip class="ml-1">Latest catalog sync in this window, and how it moved. The big number is the latest catalog sync in this window. The corner is how that count moved from the first sync in the window to the last. A day with no sync is missing from the line. The line under Services adds up every environment's service list, production and stands. The line under TF stacks adds up every tenant's stack list. Secrets is the live count of recorded secret names, not a sync, so it has no line.</InfoTip></h2>
            <span v-if="inventoryState !== 'loading'" class="text-[11px] text-slate-400">
              {{ inventoryPoints.length }} sync day(s) in the last
              {{ store.inventory?.window_days ?? 0 }} days
            </span>
          </div>

          <div class="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div v-for="card in inventoryCards" :key="card.key" class="rounded-xl border border-slate-100 px-4 py-3">
              <div class="flex items-baseline justify-between gap-2">
                <span class="text-[10px] uppercase tracking-wider text-slate-400" :title="card.valueTitle">{{ card.label }}</span>
                <span v-if="!inventoryLoading" class="text-[11px] font-medium" :class="card.deltaClass" :title="card.deltaTitle">{{ card.delta }}</span>
              </div>
              <div class="text-xl font-semibold text-slate-900" :title="card.valueTitle">
                <LoadingValue :loading="inventoryLoading" :value="card.value" />
              </div>
              <p
                v-if="card.deployed"
                class="mt-0.5 text-[11px] font-medium tabular-nums text-slate-700"
                :title="card.deployedTitle"
              >
                {{ card.deployed }}
              </p>
              <TrendChart
                class="mt-2"
                compact
                :points="inventoryPoints"
                :series="[{ key: card.key, label: card.label, stroke: card.stroke }]"
              />
            </div>
            <div class="rounded-xl border border-slate-100 px-4 py-3">
              <div class="flex items-baseline justify-between gap-2">
                <span
                  class="text-[10px] uppercase tracking-wider text-slate-400"
                  :title="SECRETS_TITLE"
                >
                  Secrets
                </span>
                <span class="text-[11px] font-medium text-slate-400" :title="SECRETS_TITLE">
                  {{ deployedSecrets.corner }}
                </span>
              </div>
              <div class="text-xl font-semibold text-slate-900" :title="SECRETS_TITLE">
                <LoadingValue :loading="deployedSecrets.loading" :value="deployedSecrets.value" />
              </div>
              <p
                v-if="deployedSecrets.line"
                class="mt-0.5 text-[11px] font-medium tabular-nums text-slate-700"
                :title="SECRETS_TITLE"
              >
                {{ deployedSecrets.line }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-100 px-4 py-3">
              <div
                class="text-[10px] uppercase tracking-wider text-slate-400"
                :title="MUTATIONS_TITLE"
              >
                k8s mutations
              </div>
              <div class="text-xl font-semibold text-slate-900" :title="MUTATIONS_TITLE">
                <LoadingValue :loading="inventoryLoading" :value="mutationsTotal" />
              </div>
              <p v-if="mutations" class="mt-0.5 text-[11px] text-slate-500">
                {{ mutations.apply.toLocaleString() }} apply ·
                {{ mutations.delete.toLocaleString() }} delete · failed included
              </p>
              <TrendChart
                v-if="mutationPoints.length"
                class="mt-2"
                compact
                :points="mutationPoints"
                :series="[{ key: 'operations', label: 'Mutations that day', stroke: '#0891b2' }]"
              />
            </div>
          </div>

          <p v-if="inventoryState === 'loading'" class="py-6 text-center" role="status">
            <LoadingValue loading />
          </p>
          <p v-else-if="inventoryState === 'empty'" class="py-6 text-center text-xs text-slate-400">
            No catalog syncs recorded in this window.
          </p>
        </section>
  </div>
</template>

<script setup>
import InfoTip from "@/components/InfoTip.vue";
import { computed } from "vue";
import { useCatalogStore } from "@/stores/catalogStore";
import TrendChart from "@/components/TrendChart.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { listState } from "@/utils/listState";
import { placedCount, placedLine } from "@/utils/placedCount";
import { k8sMutations } from "@/utils/k8sMutations";
import { deployedSecretSummary } from "@/utils/tenantDirectory";

const store = useCatalogStore();

const PLACED = {
  service_count: {
    key: "environments",
    source: "services",
    one: "in all environment lists",
    many: "in all environment lists",
    title: "Sum of the service list on every environment in the catalog, production and stands. Not an apply count.",
    valueTitle: "Service kinds in the catalog at the latest sync in this window.",
  },
  terraform_stack_count: {
    key: "deployed_in_tenants",
    source: "terraformStacks",
    one: "in all tenant lists",
    many: "in all tenant lists",
    title: "Sum of the stack list on every tenant that has a terraform class. Not a deploy count.",
    valueTitle: "Stack kinds in the catalog at the latest sync in this window.",
  },
};

function shortDay(day) {
  return String(day).slice(5);
}

const INVENTORY_SERIES = [
  { key: "service_count", label: "Services", stroke: "#2563eb" },
  { key: "environment_count", label: "Environments", stroke: "#7c3aed" },
  { key: "kubernetes_cluster_count", label: "Clusters", stroke: "#ea580c" },
  { key: "tenant_count", label: "Tenants", stroke: "#f59e0b" },
  { key: "terraform_stack_count", label: "TF stacks", stroke: "#059669" },
  { key: "ceph_cluster_count", label: "Ceph", stroke: "#e11d48" },
];

const inventoryPoints = computed(() =>
  (store.inventory?.days || []).map((entry) => ({
    label: shortDay(entry.day),
    values: entry,
  }))
);

const SECRETS_TITLE =
  "Secret names recorded after a successful secrets-stack apply. One secret is one name, however many keys it has. Not a catalog sync, so the 7 / 30 / 90 window does not move it and there is no line.";

const deployedSecrets = computed(() => {
  if (store.errors.secretKeys) {
    return { value: "—", corner: "could not load", line: "" };
  }
  if (!store.secretKeysAvailable) {
    return { value: "—", corner: "not recorded", line: "" };
  }
  if (!store.secretKeysLoaded) {
    return { loading: true, value: "", corner: "", line: "" };
  }
  const summary = deployedSecretSummary(store.secretKeys);
  const tenants = summary.tenants;
  return {
    value: summary.secrets.toLocaleString(),
    corner: "live",
    line: tenants === 1 ? "1 tenant" : `${tenants.toLocaleString()} tenants`,
  };
});

// The window switch keeps the last answer while the new one is on its way.
const inventoryLoading = computed(() => store.loading.stats || (!store.inventory && !store.errors.stats));
const inventoryState = computed(() =>
  listState({ loading: inventoryLoading.value, count: inventoryPoints.value.length, error: store.errors.stats })
);

const MUTATIONS_TITLE =
  "Each finished k8s apply or delete is one mutation. Two hundred applies and two hundred deletes are four hundred. A run that names many services still counts once. Failed runs count. Diffs do not.";
const mutations = computed(() => k8sMutations(store.activity?.days));
const mutationsTotal = computed(() =>
  mutations.value ? mutations.value.operations.toLocaleString() : "—"
);
const mutationPoints = computed(() =>
  (mutations.value?.days || []).map((entry) => ({
    label: shortDay(entry.day),
    values: { operations: entry.operations },
  }))
);

const inventoryCards = computed(() =>
  INVENTORY_SERIES.map((series) => {
    const measured = (store.inventory?.days || [])
      .map((entry) => entry[series.key])
      .filter((value) => typeof value === "number");
    const value = measured.length ? measured[measured.length - 1] : null;
    const change = measured.length > 1 ? value - measured[0] : 0;
    const placed = PLACED[series.key];
    const deployedCount = placed && !store.loading.init ? placedCount(store[placed.source], placed.key) : null;
    return {
      ...series,
      value: value ?? "—",
      valueTitle: placed?.valueTitle || "Count at the latest catalog sync in this window.",
      delta: !measured.length
        ? "no sync in this window"
        : measured.length === 1
          ? "one sync"
          : change === 0
            ? "no change"
            : `${change > 0 ? "+" : ""}${change}`,
      deltaTitle: !measured.length
        ? "No catalog sync fell in this window."
        : measured.length === 1
          ? "Only one sync fell in this window, so there is no earlier count to compare."
          : "Change from the first sync in this window to the last.",
      deltaClass: change > 0 ? "text-emerald-600" : change < 0 ? "text-red-600" : "text-slate-400",
      deployed: deployedCount == null ? "" : placedLine(deployedCount, placed),
      deployedTitle: placed?.title || "",
    };
  })
);
</script>
