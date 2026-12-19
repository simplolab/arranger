<template>
  <dialog
    ref="dialogEl"
    aria-label="Search"
    closedby="any"
    class="m-0 mx-auto mt-24 w-full max-w-xl overscroll-contain overflow-visible bg-transparent p-0 text-inherit backdrop:bg-slate-900/40 backdrop:backdrop-blur-sm"
    @close="$emit('close')"
  >
    <div class="card w-full overflow-hidden">
      <div class="border-b border-slate-100 px-4 py-3 focus-within:ring-2 focus-within:ring-inset focus-within:ring-sky-300">
        <input
          ref="inputEl"
          v-model="query"
          type="text"
          placeholder="Search catalog…"
          aria-label="Search catalog"
          role="combobox"
          aria-autocomplete="list"
          aria-controls="global-search-results"
          :aria-expanded="results.length > 0"
          :aria-activedescendant="activeId"
          name="global-search"
          autocomplete="off"
          spellcheck="false"
          class="search-field w-full border-0 bg-transparent p-0 text-sm shadow-none outline-none ring-0 focus:border-0 focus:outline-none focus:ring-0"
          @keydown.down.prevent="step(1)"
          @keydown.up.prevent="step(-1)"
          @keydown.enter="pickActive"
        />
      </div>
      <div
        id="global-search-results"
        role="listbox"
        aria-label="Search results"
        class="custom-scrollbar max-h-80 overflow-y-auto overscroll-contain p-2"
      >
        <div v-if="!results.length" class="px-3 py-6 text-center text-xs text-slate-400" role="status">
          {{ query.trim() ? "No matches" : "Type a name to search" }}
        </div>
        <button
          v-for="(item, index) in results"
          :id="`global-search-${index}`"
          :key="item.key"
          type="button"
          role="option"
          tabindex="-1"
          :aria-selected="index === active"
          class="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-100"
          :class="index === active ? 'bg-sky-50 ring-1 ring-sky-300' : ''"
          @click="pick(item)"
          @mousemove="active = index"
        >
          <span class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-500">
            {{ item.kind }}
          </span>
          <span class="font-medium text-slate-800">{{ item.label }}</span>
          <span v-if="item.meta" class="ml-auto text-xs text-slate-400">{{ item.meta }}</span>
        </button>
      </div>
    </div>
  </dialog>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { moveActive } from "@/utils/searchNav";
import { secretSearchItems } from "@/utils/secretIndex";

const emit = defineEmits(["close"]);
const store = useCatalogStore();
const router = useRouter();
const query = ref("");
const inputEl = ref(null);
const dialogEl = ref(null);

const results = computed(() => {
  const q = query.value.trim().toLowerCase();
  if (!q) return [];
  const out = [];

  for (const env of store.environments) {
    if (env.name.toLowerCase().includes(q)) {
      out.push({
        key: `e-${env.name}`,
        kind: "env",
        label: env.name,
        meta: env.tenant,
        to: { name: "environment", params: { envName: env.name } },
      });
    }
  }

  for (const service of store.services) {
    if (!service.name.toLowerCase().includes(q)) continue;
    out.push({
      key: `s-${service.name}`,
      kind: "service",
      label: service.name,
      meta: service.service_type,
      to: { name: "service", params: { serviceName: service.name } },
    });
  }

  const catalogNames = new Set(store.services.map((service) => service.name.toLowerCase()));
  for (const [envName, index] of Object.entries(store.liveK8sStateByEnv)) {
    for (const row of index?.services || []) {
      const name = row.service;
      if (!name || catalogNames.has(name.toLowerCase())) continue;
      if (!name.toLowerCase().includes(q)) continue;
      out.push({
        key: `s-${name}-${envName}`,
        kind: "service",
        label: name,
        meta: envName,
        to: {
          name: "service-in-env",
          params: { envName, serviceName: name },
        },
      });
    }
  }

  out.push(...secretSearchItems(q, { snapshotsByEnv: store.liveK8sStateByEnv, tenantRows: store.secretKeys }));

  return out.slice(0, 20);
});

const active = ref(0);
const activeId = computed(() => (results.value.length ? `global-search-${active.value}` : undefined));

watch(results, () => {
  active.value = 0;
});

function step(delta) {
  active.value = moveActive(active.value, delta, results.value.length);
  nextTick(() => document.getElementById(activeId.value)?.scrollIntoView({ block: "nearest" }));
}

function pickActive(event) {
  if (event.isComposing) return;
  const item = results.value[active.value];
  if (item) pick(item);
}

function pick(item) {
  router.push(item.to);
  dialogEl.value?.close();
}

onMounted(() => {
  dialogEl.value?.showModal();
  inputEl.value?.focus();
  store.ensureSnapshotPlacements();
  if (!store.secretKeysLoaded) store.loadSecretKeys();
});
</script>
