<template>
  <div v-if="pageCount > 1" class="flex flex-wrap items-center justify-end gap-1">
    <button
      type="button"
      class="inline-flex h-8 min-w-[2rem] items-center justify-center rounded-md px-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
      :disabled="page <= 1"
      @click="$emit('go', page - 1)"
    >
      Prev
    </button>
    <template v-for="(item, index) in pagerItems" :key="`${item}-${index}`">
      <span v-if="item === '…'" class="px-1 text-xs text-slate-400">…</span>
      <button
        v-else
        type="button"
        class="inline-flex h-8 min-w-[2rem] items-center justify-center rounded-md px-2 text-xs font-semibold transition"
        :class="item === page ? 'bg-blue-50 text-blue-800' : 'text-slate-600 hover:bg-slate-100'"
        @click="$emit('go', item)"
      >
        {{ item }}
      </button>
    </template>
    <button
      type="button"
      class="inline-flex h-8 min-w-[2rem] items-center justify-center rounded-md px-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
      :disabled="page >= pageCount"
      @click="$emit('go', page + 1)"
    >
      Next
    </button>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { pageWindow } from "@/utils/format";

const props = defineProps({
  page: { type: Number, required: true },
  pageCount: { type: Number, required: true },
});

defineEmits(["go"]);

const pagerItems = computed(() => pageWindow(props.page, props.pageCount));
</script>
