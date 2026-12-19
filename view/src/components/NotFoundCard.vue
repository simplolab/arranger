<template>
  <section class="card px-5 py-10 text-center" role="alert">
    <h1 class="text-heading-md">
      <template v-if="name"><span class="font-mono">{{ name }}</span> not found</template>
      <template v-else>Page not found</template>
    </h1>
    <p class="text-caption mt-2">{{ hint }}</p>
    <div class="mt-4 flex flex-wrap items-center justify-center gap-3 text-sm font-semibold">
      <RouterLink
        :to="{ name: 'operations' }"
        class="rounded text-blue-700 hover:text-blue-800 focus-visible:ring-2 focus-visible:ring-sky-400"
      >{{ LABELS.operations }}</RouterLink>
      <button
        v-if="openSearch"
        type="button"
        class="rounded text-blue-700 hover:text-blue-800 focus-visible:ring-2 focus-visible:ring-sky-400"
        @click="openSearch()"
      >
        Search (⌘K)
      </button>
    </div>
  </section>
</template>

<script setup>
import { LABELS } from "@/utils/labels";
import { inject } from "vue";
import { RouterLink } from "vue-router";

defineProps({
  name: { type: String, default: "" },
  hint: { type: String, default: "Nothing in the catalog or the journal has this name." },
});

const openSearch = inject("openSearch", null);
</script>
