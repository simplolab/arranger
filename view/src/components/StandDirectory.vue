<template>
  <section class="card px-5 py-5">
    <h2 class="text-sm font-semibold text-slate-800">
      The stands
      <InfoTip class="ml-1">
        Who holds each disposable stand right now. Never-used stands are not listed.
        <template v-if="summary.stands">
          {{ summary.stands }} disposable stands, default ttl {{ report.ttl_days }}d.
        </template>
        Only a finished apply or delete, or a claim by <code>stand.up</code>, moves a stand; a
        diff, a build or a kubectl by hand leave it where it was — the same rule as the vacant
        badge and arranger's <code>stand.reap</code>. A stand's own <code>ttl</code> label wins.
        Operations and sessions in a time window are on Statistics → Stands.
      </InfoTip>
    </h2>

    <p v-if="store.errors.standStats" class="mt-4 text-sm text-red-700">
      {{ store.errors.standStats }}
    </p>
    <p v-else-if="!report" class="py-6 text-center" role="status"><LoadingValue loading /></p>
    <template v-else>
      <div class="mt-4 flex flex-wrap items-center gap-2">
        <input
          v-model="query"
          type="search"
          name="stand-filter"
          aria-label="Filter stands by name"
          autocomplete="off"
          spellcheck="false"
          placeholder="Filter by name…"
          class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
        />
        <span class="ml-auto text-xs text-slate-400">{{ filtered.length }} of {{ used.length }}</span>
      </div>

      <table class="mt-3 w-full text-xs">
        <thead class="text-[10px] uppercase tracking-wider text-slate-400">
          <tr>
            <th class="py-1 text-left font-medium">Stand</th>
            <th class="py-1 text-left font-medium">State</th>
            <th class="py-1 text-left font-medium">Owner</th>
            <th class="py-1 text-right font-medium" title="days idle / ttl">Idle</th>
            <th class="py-1 pl-6 text-left font-medium">Last apply or delete</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="stand in filtered" :key="stand.environment" class="border-t border-slate-100 transition hover:bg-slate-100">
            <td class="py-1.5">
              <span class="inline-flex min-w-0 max-w-full items-center gap-1">
                <RouterLink
                  class="truncate font-medium text-slate-700 hover:text-blue-700"
                  :to="{ name: 'environment', params: { envName: stand.environment } }"
                >
                  {{ stand.environment }}
                </RouterLink>
                <CopyName icon-only :value="stand.environment" />
              </span>
            </td>
            <td class="py-1.5">
              <span
                class="inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset"
                :class="STAND_STATE_STYLE[stand.state].badge"
              >
                {{ STAND_STATE_STYLE[stand.state].label }}
              </span>
            </td>
            <td class="max-w-[16rem] truncate py-1.5 text-slate-500" :title="ownerTitle(stand)">
              {{ stand.owner }}
              <span
                v-if="stand.state === 'claimed'"
                class="ml-1 text-amber-700"
                :title="formatTime(stand.taken_at)"
              >
                {{ takenByText(stand.taken_by) }} {{ relativeTime(stand.taken_at) }}
              </span>
            </td>
            <td
              class="py-1.5 text-right tabular-nums"
              :class="stand.state === 'expired' ? 'font-semibold text-rose-700' : 'text-slate-500'"
            >
              {{ idleLabel(stand) }}
            </td>
            <td class="truncate py-1.5 pl-6 text-slate-500">
              <template v-if="stand.last">
                <span
                  class="action-pill"
                  :class="stand.last.action === 'apply' ? 'action-apply' : 'action-delete'"
                >
                  {{ stand.last.action }}
                </span>
                <RouterLink
                  v-if="stand.last.status !== 'succeeded' && standLastOperationTo(stand)"
                  class="ml-1 font-semibold text-rose-700 hover:underline"
                  :to="standLastOperationTo(stand)"
                  title="Opens that operation"
                >
                  {{ stand.last.status }}
                </RouterLink>
                <span v-else-if="stand.last.status !== 'succeeded'" class="ml-1 font-semibold text-rose-700">
                  {{ stand.last.status }}
                </span>
                <span class="ml-1.5">{{ stand.last.initiator || "—" }}</span>
                <span class="ml-1.5 text-slate-400" :title="formatTime(stand.last.occurred_at)">
                  {{ relativeTime(stand.last.occurred_at) }}
                </span>
              </template>
              <span v-else class="text-slate-400">—</span>
            </td>
          </tr>
        </tbody>
      </table>

      <p v-if="!filtered.length" class="py-6 text-center text-xs text-slate-400">No stands match.</p>
    </template>
  </section>
</template>

<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import CopyName from "@/components/CopyName.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import InfoTip from "@/components/InfoTip.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import { formatTime, relativeTime } from "@/utils/format";
import { takenByText } from "@/utils/standClaim";
import { STAND_STATE_STYLE, idleLabel, standLastOperationTo } from "@/utils/standStats";

const store = useCatalogStore();
const query = ref("");

const report = computed(() => store.stands);
const summary = computed(() => report.value?.summary || {});
const used = computed(() => (report.value?.stands || []).filter((stand) => stand.state !== "never"));

const filtered = computed(() => {
  const needle = query.value.trim().toLowerCase();
  if (!needle) return used.value;
  return used.value.filter((stand) => {
    const state = STAND_STATE_STYLE[stand.state]?.label || "";
    return [stand.environment, stand.owner, state].some((value) =>
      String(value || "")
        .toLowerCase()
        .includes(needle)
    );
  });
});

function ownerTitle(stand) {
  return stand.state === "claimed"
    ? `${stand.owner} · ${takenByText(stand.taken_by)} ${relativeTime(stand.taken_at)}`
    : stand.owner;
}
</script>
