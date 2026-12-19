<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-6">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-heading-md">Statistics <InfoTip class="ml-1">{{ caption }}</InfoTip></h1>
        </div>
        <DaysWindow :model-value="windowDays" :options="STATS_DAYS_OPTIONS" @update:model-value="setWindowDays" />
      </header>

      <PageTabs :tabs="tabLinks" :active="pageTab" label="Statistics sections" />

      <p v-if="store.errors.stats" class="card px-5 py-4 text-sm text-red-700">
        {{ store.errors.stats }}
      </p>

      <ActivityStats v-if="pageTab === 'activity'" />
      <ReleaseStats v-else-if="pageTab === 'releases'" />
      <StandsStats v-else-if="pageTab === 'stands'" />
      <InventoryStats v-else />
    </div>
  </div>
</template>

<script setup>
import DaysWindow from "@/components/DaysWindow.vue";
import PageTabs from "@/components/PageTabs.vue";
import InfoTip from "@/components/InfoTip.vue";
import { computed, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { STATS_DAYS_OPTIONS, parseWindowDays } from "@/utils/opsDays";
import ActivityStats from "@/components/ActivityStats.vue";
import InventoryStats from "@/components/InventoryStats.vue";
import ReleaseStats from "@/components/ReleaseStats.vue";
import StandsStats from "@/components/StandsStats.vue";

const WINDOWS = [7, 30, 90];
const CAPTIONS = {
  activity: "How much we change, where, and what a failure actually was.",
  releases: "Release semver builds, production applies, and whether a test ran before them.",
  stands: "How many disposable stands are up, how long a stand lives, and what failed. Who holds one is Catalog → Stands.",
  inventory: "How the catalog grew over the window, and how many k8s mutations finished.",
};

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();

const pageTabs = computed(() =>
  [
    { id: "activity", label: "Activity", title: "Finished runs: volume, failures, waits, drift" },
    {
      id: "releases",
      label: "Releases",
      title: "Semver bumps, production applies, and tests that did not run",
    },
    {
      id: "stands",
      label: "Stands",
      title: "Disposable stands and who holds them",
      when: store.standStatsAvailable,
    },
    { id: "inventory", label: "Inventory", title: "Catalog counts over time and k8s mutations" },
  ].filter((tab) => tab.when !== false)
);

function queryTab(raw) {
  const id = Array.isArray(raw) ? raw[0] : raw;
  if (id === "inventory") return "inventory";
  if (id === "stands") return "stands";
  if (id === "releases") return "releases";
  return "activity";
}

const pageTab = computed(() => {
  const id = queryTab(route.query.tab);
  if (id === "stands" && !store.standStatsAvailable) return "activity";
  return id;
});

const caption = computed(() => CAPTIONS[pageTab.value]);

function tabTo(id) {
  const query = { ...route.query };
  if (id === "activity") delete query.tab;
  else query.tab = id;
  return { name: "stats", query };
}

const tabLinks = computed(() =>
  pageTabs.value.map((tab) => ({ id: tab.id, label: tab.label, title: tab.title, to: tabTo(tab.id) }))
);

function selectTab(id) {
  const query = { ...route.query };
  if (id === "activity") delete query.tab;
  else query.tab = id;
  router.replace({ name: "stats", query });
}

const windowDays = computed(() => parseWindowDays(route.query.days, WINDOWS, 30));

function setWindowDays(days) {
  router.replace({ name: "stats", query: { ...route.query, days: String(days) } });
}

watch(
  windowDays,
  (days) => {
    const loaded = store.activity && store.quality && store.inventory;
    if (!loaded || days !== store.statsDays) store.loadStats(days);
  },
  { immediate: true }
);

watch(
  pageTab,
  (tab) => {
    if (tab === "inventory") store.loadSnapshotPlacements();
  },
  { immediate: true }
);

watch(
  () => store.standStatsAvailable,
  (available) => {
    if (!available && queryTab(route.query.tab) === "stands") selectTab("activity");
  }
);
</script>
