<template>
  <section class="card px-5 py-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="text-sm font-semibold text-slate-800">
        Users
        <InfoTip class="ml-1">
          Everyone who ran something: finished operations of every kind, CLI runs from the audit
          log and closed manual tasks, each under the name a journal row shows in <code>by</code>.
          A laptop run is <code>local:name</code>, a Slack run <code>slack:name</code>; one human
          on two channels is two rows. The window is the journal's calendar; All time reads
          everything.
        </InfoTip>
      </h2>
      <DaysWindow
        :model-value="store.usersDays"
        label="Users time window"
        @update:model-value="store.loadUsers($event)"
      />
    </div>

    <p v-if="store.errors.users" class="mt-4 text-sm text-red-700">{{ store.errors.users }}</p>
    <p v-else-if="store.users == null" class="py-6 text-center" role="status">
      <LoadingValue loading />
    </p>
    <template v-else>
      <div class="mt-4 flex flex-wrap items-center gap-2">
        <input
          v-model="query"
          type="search"
          name="user-filter"
          aria-label="Filter users by name or channel"
          autocomplete="off"
          spellcheck="false"
          placeholder="Filter by name…"
          class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
        />
        <span class="ml-auto text-xs text-slate-400">{{ rangeLabel }}</span>
      </div>

      <table v-if="rows.length" class="mt-3 w-full text-xs">
        <thead class="text-[10px] uppercase tracking-wider text-slate-400">
          <tr>
            <th class="py-1 text-left font-medium">User</th>
            <th class="py-1 text-left font-medium">Channel</th>
            <th class="py-1 text-right font-medium">Operations</th>
            <th class="py-1 text-right font-medium">Failed</th>
            <th class="py-1 text-right font-medium" title="Finished CLI runs in the audit log">Audit runs</th>
            <th class="py-1 pl-6 text-left font-medium">Last seen</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="user in rows"
            :key="user.name"
            class="border-t border-slate-100 transition hover:bg-slate-100"
          >
            <td class="py-1.5">
              <span class="inline-flex min-w-0 max-w-full items-center gap-1">
                <RouterLink
                  :to="operationsByTo(user.name, store.usersDays)"
                  class="truncate font-mono font-medium text-slate-700 hover:text-blue-700"
                  :title="`Operations by ${user.name}`"
                >
                  {{ user.name }}
                </RouterLink>
                <CopyName icon-only :value="user.name" />
              </span>
            </td>
            <td class="py-1.5 text-slate-500">{{ channelLabel(user.channel) || "—" }}</td>
            <td class="py-1.5 text-right tabular-nums text-slate-700">{{ user.operations }}</td>
            <td
              class="py-1.5 text-right tabular-nums"
              :class="user.failed ? 'font-semibold text-rose-700' : 'text-slate-400'"
            >
              {{ user.failed }}
            </td>
            <td class="py-1.5 text-right tabular-nums text-slate-700">{{ user.runs }}</td>
            <td class="py-1.5 pl-6 text-slate-500" :title="formatTime(user.last_at)">
              {{ relativeTime(user.last_at) }}
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="py-6 text-center text-xs text-slate-400">{{ emptyText }}</p>
    </template>
  </section>
</template>

<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import CopyName from "@/components/CopyName.vue";
import DaysWindow from "@/components/DaysWindow.vue";
import InfoTip from "@/components/InfoTip.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { formatTime, relativeTime } from "@/utils/format";
import { channelLabel, filterUsers } from "@/utils/userDirectory";
import { operationsByTo } from "@/utils/opsBy";

const store = useCatalogStore();
const query = ref("");

const rows = computed(() => filterUsers(store.users, query.value));
const rangeLabel = computed(() => `${rows.value.length} of ${(store.users || []).length}`);
const emptyText = computed(() => {
  if (query.value.trim()) return "No users match.";
  if (store.usersDays === "all") return "Nobody has run anything yet.";
  return store.usersDays === 1
    ? "Nobody ran anything today."
    : `Nobody ran anything in the last ${store.usersDays} days.`;
});

store.loadUsers();
</script>
