<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <PagePath :crumbs="crumbs" />
      <p
        v-if="store.errors.focusedOperation"
        class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ store.errors.focusedOperation }}
      </p>
      <OperationList
        v-if="row"
        :title="operationTitle(row)"
        subtitle="This operation"
        :operations="[row]"
        :detail="store.focusedOperation"
        :highlight-id="operationId"
        keep-open
      />
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, watch } from "vue";
import { useRoute } from "vue-router";
import OperationList from "@/components/OperationList.vue";
import PagePath from "@/components/PagePath.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { operationTitle } from "@/utils/format";
import { operationSummary } from "@/utils/operationSummary";

const route = useRoute();
const store = useCatalogStore();
const operationId = computed(() => String(route.params.operationId || ""));

const row = computed(() => {
  const summary = operationSummary(store.focusedOperation);
  return summary && summary.operation_id === operationId.value ? summary : null;
});

const crumbs = computed(() => [
  { key: "operations", label: "Operations", to: { name: "operations" } },
  { key: "operation", label: row.value ? operationTitle(row.value) : operationId.value },
]);

watch(operationId, (id) => store.loadFocusedOperation(id), { immediate: true });

watch(
  () => [store.focusedOperation, route.hash],
  async () => {
    const id = route.hash.replace(/^#/, "");
    if (!id) return;
    await nextTick();
    document.getElementById(id)?.scrollIntoView({ block: "center" });
  }
);
</script>
