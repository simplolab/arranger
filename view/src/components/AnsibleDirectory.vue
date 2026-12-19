<template>
  <section class="card px-5 py-5">
    <h2 class="text-sm font-semibold text-slate-800">
      Ansible inventories
      <InfoTip class="ml-1">
        Live catalog, not a history. Each inventory, the groups it declares, and its nodes.
        A name opens that inventory or that node.
      </InfoTip>
    </h2>
    <p v-if="!store.ansibleInventories.length" class="mt-3 text-xs text-slate-400">
      No Ansible inventories in the catalog.
    </p>
    <template v-else>
      <div class="mt-3 flex flex-wrap items-center gap-2">
        <input
          v-model="query"
          type="search"
          name="ansible-filter"
          aria-label="Filter inventories by name, node or address"
          autocomplete="off"
          spellcheck="false"
          placeholder="Filter by name…"
          class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
        />
        <span class="ml-auto text-xs text-slate-400">{{ rangeLabel }}</span>
        <CollapseAllButton :disabled="!open.size" @collapse="collapseAll" />
      </div>
      <p v-if="!rows.length" class="mt-3 text-xs text-slate-400">No inventories match.</p>
      <div v-else class="mt-3 space-y-2">
        <article v-for="inventory in rows" :key="inventory.name" class="rounded-xl border border-slate-100">
          <div
            role="button"
            tabindex="0"
            class="flex w-full items-center gap-2 px-4 py-2 text-left transition hover:bg-slate-100"
            :aria-expanded="isOpen(inventory.name)"
            @click="toggle(inventory.name)"
            @keydown.enter.self.prevent="toggle(inventory.name)"
            @keydown.space.self.prevent
            @keyup.space.self.prevent="toggle(inventory.name)"
          >
            <svg
              class="h-3 w-3 shrink-0 self-center text-slate-400 transition-transform"
              :class="isOpen(inventory.name) ? 'rotate-90' : ''"
              viewBox="0 0 20 20"
              fill="currentColor"
              aria-hidden="true"
            >
              <path
                fill-rule="evenodd"
                d="M7.21 14.77a.75.75 0 01.02-1.06L11.168 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z"
                clip-rule="evenodd"
              />
            </svg>
            <RouterLink
              :to="inventoryTo(inventory.name)"
              class="font-mono text-sm font-semibold text-slate-900 hover:underline"
              @click.stop
            >{{ inventory.name }}</RouterLink>
            <CopyName icon-only :value="inventory.name" />
            <span
              v-if="inventory.dynamic"
              class="shrink-0 text-[10px] text-slate-400"
              title="Hosts come from NetBox, not from the inventory file"
            >netbox</span>
            <span
              v-if="inventory.description"
              class="ml-auto min-w-0 truncate text-[11px] text-slate-500"
            >{{ inventory.description }}</span>
            <span class="shrink-0 text-[11px] tabular-nums text-slate-400" :class="inventory.description ? '' : 'ml-auto'">
              {{ nodeCount(inventory) }}
            </span>
          </div>
          <div v-if="isOpen(inventory.name)" class="space-y-3 px-4 pb-3 pl-9">
            <div v-if="inventory.groups?.length">
              <div class="text-[10px] uppercase tracking-wider text-slate-400">Groups · {{ inventory.groups.length }}</div>
              <div class="mt-1 flex flex-wrap gap-1">
                <span
                  v-for="group in inventory.groups"
                  :key="group"
                  class="rounded border border-slate-300 bg-white px-1.5 py-px font-mono text-[11px] font-semibold leading-4 text-slate-800"
                >{{ group }}</span>
              </div>
            </div>
            <div>
              <div class="text-[10px] uppercase tracking-wider text-slate-400">Nodes · {{ inventory.hosts.length }}</div>
              <p v-if="!inventory.hosts.length" class="mt-1 text-[11px] text-slate-400">
                {{ inventory.dynamic ? "The nodes come from NetBox, so the catalog lists none." : "No nodes in the catalog." }}
              </p>
              <ul v-else class="mt-1 space-y-px">
                <li v-for="host in inventory.hosts" :key="host.name">
                  <RouterLink
                    :to="hostTo(inventory.name, host.name)"
                    class="flex items-center gap-2 rounded-md px-1 py-0.5 font-mono text-[12px] text-slate-700 transition hover:bg-slate-100"
                  >
                    <span class="min-w-0 truncate">{{ host.name }}</span>
                    <span v-if="host.address" class="ml-auto shrink-0 text-[11px] text-slate-400">{{ host.address }}</span>
                  </RouterLink>
                </li>
              </ul>
            </div>
          </div>
        </article>
      </div>
    </template>
  </section>
</template>

<script setup>
import CollapseAllButton from "@/components/CollapseAllButton.vue";
import CopyName from "@/components/CopyName.vue";
import InfoTip from "@/components/InfoTip.vue";
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { ansibleHostPageTo, ansibleInventoryPageTo, inventoryRows } from "@/utils/ansibleInventory";
import { withDays } from "@/utils/opsDays";

const store = useCatalogStore();
const query = ref("");
const open = ref(new Set());

const rows = computed(() => inventoryRows(store.ansibleInventories, query.value));
const rangeLabel = computed(() =>
  rows.value.length ? `${rows.value.length} of ${store.ansibleInventories.length}` : "nothing matches"
);

function isOpen(name) {
  return open.value.has(name);
}

function toggle(name) {
  const next = new Set(open.value);
  if (next.has(name)) next.delete(name);
  else next.add(name);
  open.value = next;
}

function collapseAll() {
  open.value = new Set();
}

function nodeCount(inventory) {
  const count = inventory.hosts.length;
  if (!count) return inventory.dynamic ? "from NetBox" : "0";
  return String(count);
}

function inventoryTo(name) {
  return withDays(ansibleInventoryPageTo(name), store.opsDaysFilter);
}

function hostTo(inventory, host) {
  return withDays(ansibleHostPageTo(inventory, host), store.opsDaysFilter);
}
</script>
