<template>
  <div id="app" class="h-screen m-0 p-0">
    <div
      v-if="isLoading"
      class="fixed inset-0 z-50 flex items-center justify-center bg-white/90 backdrop-blur-sm"
    >
      <div class="card p-8 text-center">
        <div class="mx-auto mb-6 h-14 w-14 animate-spin motion-reduce:[animation-duration:3s] rounded-full border-b-2 border-primary-600" />
        <h2 class="text-heading-md text-slate-900">Loading data…</h2>
      </div>
    </div>
    <RouterView v-else />
  </div>
</template>

<script setup>
import { ref, onMounted, onErrorCaptured } from "vue";
import { RouterView } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { useErrorHandler } from "@/composables/useErrorHandler";

const isLoading = ref(true);
const store = useCatalogStore();
const { handleError } = useErrorHandler();

onMounted(async () => {
  try {
    await store.initialize();
  } catch (error) {
    handleError(error, "Initialization");
  } finally {
    isLoading.value = false;
  }
});

onErrorCaptured((error, _instance, info) => {
  handleError(error, `Component (${info})`);
  return false;
});
</script>
