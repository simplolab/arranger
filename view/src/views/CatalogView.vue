<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-6">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-heading-md">
            {{ LABELS.catalog }}
            <InfoTip class="ml-1">
              Services, stacks, Ansible inventories, tenants with their secrets, disposable stands,
              users, Ceph clusters and tool versions, one rubric at a time (`?tab=`). On Services and Stacks, Last 30 days
              is what the catalog first saw in that time. Stands is who holds each disposable
              stand right now; it has no time window. Users is everyone who ran something, with its
              own window.
            </InfoTip>
          </h1>
        </div>
      </header>

      <PageTabs :tabs="tabLinks" :active="tab" label="Catalog rubrics" />

      <StandDirectory v-if="tab === 'stands'" />
      <UserDirectory v-else-if="tab === 'users'" />
      <AnsibleDirectory v-else-if="tab === 'ansible'" />
      <CatalogStats v-else />
    </div>
  </div>
</template>

<script setup>
import PageTabs from "@/components/PageTabs.vue";
import InfoTip from "@/components/InfoTip.vue";
import { computed, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { LABELS } from "@/utils/labels";
import CatalogStats from "@/components/CatalogStats.vue";
import StandDirectory from "@/components/StandDirectory.vue";
import AnsibleDirectory from "@/components/AnsibleDirectory.vue";
import UserDirectory from "@/components/UserDirectory.vue";
import { CATALOG_TABS, catalogTabQuery, parseCatalogTab } from "@/utils/catalogTab";

const store = useCatalogStore();
const route = useRoute();
const router = useRouter();

const tab = computed(() => parseCatalogTab(route.query));
const counts = computed(() => ({
  services: store.services.length,
  stacks: store.terraformStacks.length,
  ansible: store.ansibleInventories.length,
  tenants: store.tenants.length,
  ceph: Array.isArray(store.cephClusters) ? store.cephClusters.length : null,
  users: Array.isArray(store.users) ? store.users.length : null,
  stands: Array.isArray(store.stands?.stands)
    ? store.stands.stands.filter((stand) => stand.state !== "never").length
    : null,
}));
const tabLinks = computed(() =>
  CATALOG_TABS.filter(
    (item) =>
      (item.id !== "stands" || store.standStatsAvailable) &&
      (item.id !== "ansible" || store.ansibleInventories.length || tab.value === "ansible")
  ).map((item) => ({
    ...item,
    count: counts.value[item.id] ?? null,
    loading:
      (item.id === "ceph" && store.cephClusters == null) ||
      (item.id === "stands" &&
        store.stands == null &&
        store.standStatsAvailable &&
        !store.errors.standStats),
    to: { name: "catalog", query: catalogTabQuery(route.query, item.id) },
  }))
);

watch(
  tab,
  (name) => {
    if (name === "stands") store.loadStandStats();
  },
  { immediate: true }
);

watch(
  () => store.standStatsAvailable,
  (available) => {
    if (!available && tab.value === "stands") {
      router.replace({ name: "catalog", query: catalogTabQuery(route.query, "services") });
    }
  }
);

store.loadSnapshotPlacements();
store.loadCephClusters();
store.loadStandStats();
store.loadSecretKeys();
</script>
