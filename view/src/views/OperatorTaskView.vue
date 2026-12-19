<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <PagePath :crumbs="crumbs" />
      <p
        v-if="store.errors.linkedTask"
        class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
      >
        {{ store.errors.linkedTask }}
      </p>
      <p v-else-if="pending" class="px-5 py-10 text-center" role="status">
        <LoadingValue loading />
      </p>
      <OperatorTaskList
        v-else-if="row"
        :title="row.task"
        subtitle="This task"
        :tasks="[row]"
        :highlight-id="taskId"
        keep-open
      />
    </div>
  </div>
</template>

<script setup>
import { computed, watch } from "vue";
import { useRoute } from "vue-router";
import LoadingValue from "@/components/LoadingValue.vue";
import OperatorTaskList from "@/components/OperatorTaskList.vue";
import PagePath from "@/components/PagePath.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { LABELS } from "@/utils/labels";

const route = useRoute();
const store = useCatalogStore();
const taskId = computed(() => String(route.params.taskId || ""));
const row = computed(() =>
  store.linkedTask?.id === taskId.value ? store.linkedTask : null
);
const pending = computed(() => !row.value && !store.errors.linkedTask);

const crumbs = computed(() => [
  { key: "tasks", label: LABELS.taskRunner, to: { name: "task-runner" } },
  { key: "task", label: row.value?.task || taskId.value },
]);

watch(taskId, (id) => store.loadLinkedTask(id), { immediate: true });
</script>
