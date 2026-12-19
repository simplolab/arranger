<template>
  <label class="flex min-w-0 items-center gap-2">
    <span class="shrink-0 text-[10px] uppercase tracking-wider text-slate-400">command</span>
    <input
      v-model="draft"
      type="text"
      name="command"
      aria-label="Filter by command"
      autocomplete="off"
      spellcheck="false"
      placeholder="inv …"
      maxlength="200"
      class="search-field w-full min-w-48 rounded-md border border-slate-200 bg-white px-2 py-1 font-mono text-xs text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
      @input="schedule"
      @keydown.enter.prevent="commit"
    />
  </label>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from "vue";

const props = defineProps({
  modelValue: { type: String, default: "" },
});
const emit = defineEmits(["update:modelValue"]);

const draft = ref(props.modelValue);
let timer = null;

watch(
  () => props.modelValue,
  (value) => {
    draft.value = value;
  }
);

function commit() {
  if (timer) {
    clearTimeout(timer);
    timer = null;
  }
  const next = draft.value.trim();
  if (next === props.modelValue) return;
  emit("update:modelValue", next);
}

function schedule() {
  if (timer) clearTimeout(timer);
  timer = setTimeout(commit, 300);
}

onBeforeUnmount(() => {
  if (timer) clearTimeout(timer);
});
</script>
