<template>
  <PageTabs :tabs="tabs" :active="active" label="Journal" />
</template>

<script setup>
import PageTabs from "@/components/PageTabs.vue";
import { LABELS } from "@/utils/labels";

defineProps({
  /** `operations` or `runs`. */
  active: { type: String, required: true },
});

// Two journals of the same work, never one list: an operation row is a change
// to infrastructure, a run row is one finished `inv` task, and a run can have
// no operations at all.
const tabs = [
  { id: "operations", label: LABELS.operations, to: { name: "operations" }, title: "Changes and checks of infrastructure" },
  { id: "runs", label: LABELS.runs, to: { name: "audit" }, title: "Every recorded inv task: who ran what from the CLI" },
];
</script>
