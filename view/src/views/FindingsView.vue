<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-6">
      <header>
        <h1 class="text-heading-md">
          Findings
          <InfoTip class="ml-1">
            One section at a time (`?tab=`). Terraform drift is the nightly scan.
            k8s, Terraform failing, Ansible failing, and Tests are what is still failing.
            Failed operations in a time window are on Operations with Failed selected.
          </InfoTip>
        </h1>
      </header>

      <PageTabs :tabs="tabLinks" :active="tab" label="Findings sections" />

      <TerraformDriftCard v-if="tab === 'drift'" />
      <StillFailingCard v-else :key="tab" :section="tab" />
    </div>
  </div>
</template>

<script setup>
import InfoTip from "@/components/InfoTip.vue";
import PageTabs from "@/components/PageTabs.vue";
import { computed, onMounted } from "vue";
import { useRoute } from "vue-router";
import TerraformDriftCard from "@/components/TerraformDriftCard.vue";
import StillFailingCard from "@/components/StillFailingCard.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { findingsAttention, redServicesOnStands } from "@/utils/redPairs";
import { FINDINGS_TABS, findingsTabQuery, parseFindingsTab } from "@/utils/findingsTab";

const store = useCatalogStore();
const route = useRoute();

const tab = computed(() => parseFindingsTab(route.query));
const counts = computed(() =>
  findingsAttention({
    driftRows: store.driftFindings,
    stacks: store.terraformStacks,
    redServices:
      store.redServices == null
        ? null
        : redServicesOnStands(store.redServices, store.liveK8sStateByEnv),
    redTests: store.redTests,
    lampOnly: store.lampOnlyStands,
    ansible: store.ansibleInventories,
  })
);
function countPending(id) {
  if (id === "kubernetes") return store.redServices == null && !store.errors.redServices;
  if (id === "tests") return store.redTests == null && !store.errors.redTests;
  return false;
}
const tabLinks = computed(() =>
  FINDINGS_TABS.map((item) => ({
    ...item,
    count: countPending(item.id) ? null : counts.value[item.id],
    loading: countPending(item.id),
    to: { name: "findings", query: findingsTabQuery(route.query, item.id) },
  }))
);

onMounted(() => {
  store.loadRedServices({ journal: true, force: true });
  store.loadRedTests({ journal: true, force: true });
});
</script>
