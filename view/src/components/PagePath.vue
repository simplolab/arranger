<template>
  <nav
    aria-label="Path"
    class="flex flex-wrap items-center gap-2 text-slate-500"
    :class="heading ? 'font-normal' : 'text-xs'"
  >
    <template v-for="(crumb, index) in crumbs" :key="crumb.key">
      <span v-if="index" aria-hidden="true">/</span>
      <RouterLink
        v-if="crumb.to"
        :to="crumb.to"
        class="hover:text-blue-700"
        @click="activate(crumb)"
      >
        {{ crumb.label }}
      </RouterLink>
      <button
        v-else-if="crumb.focus"
        type="button"
        class="hover:text-blue-700"
        :title="`Show ${crumb.label} in the sidebar`"
        @click="activate(crumb)"
      >
        {{ crumb.label }}
      </button>
      <span v-else class="font-semibold text-slate-700" aria-current="page">{{ crumb.label }}</span>
    </template>
  </nav>
</template>

<script setup>
import { RouterLink } from "vue-router";
import { focusSidebar } from "@/utils/sidebarFocus";

defineProps({
  crumbs: { type: Array, required: true },
  heading: { type: Boolean, default: false },
});

function activate(crumb) {
  if (crumb.focus) focusSidebar(crumb.focus);
}
</script>
