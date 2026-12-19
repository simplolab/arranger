<template>
  <div v-if="store.hasDriftScan" class="card px-5 py-3 text-xs">
    <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
      <span class="font-semibold text-slate-700">Nightly scan</span>

      <template v-if="row">
        <DriftBadge v-for="badge in badges" :key="badge.kind" :badge="badge" />
        <span class="text-slate-400" :title="scanTitle">{{ relativeTime(row.occurred_at) }}</span>
        <span v-if="deployedRef" class="font-mono text-[11px] text-slate-500" :title="deployedTitle">
          deployed from {{ deployedRef }}
        </span>
        <span v-if="scanRef" class="ml-auto font-mono text-[11px] text-slate-400" :title="scanRefTitle">
          scanned on {{ scanRef }}
        </span>
      </template>

      <span v-else class="text-slate-400">
        This stack was not in the last scan, which is not the same as clean.
      </span>
    </div>

    <p v-if="excludedReason" class="mt-3 border-t border-slate-100 pt-3 text-[11px] leading-relaxed text-slate-500">
      Excluded from the nightly scan on purpose, which is not the same as clean:
      {{ excludedReason }}.
    </p>

    <p v-if="error" class="mt-3 border-t border-slate-100 pt-3 font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-slate-600">
      {{ error }}
    </p>

    <div v-for="group in resourceGroups" :key="group.kind" class="mt-3 border-t border-slate-100 pt-3">
      <p class="text-[11px] font-semibold text-slate-500">{{ group.title }}</p>
      <ul class="mt-1 space-y-0.5 font-mono text-[11px] text-slate-600">
        <li v-for="resource in group.resources" :key="resource">{{ resource }}</li>
      </ul>
    </div>
  </div>
</template>

<script setup>
/**
 * What last night's drift scan found for the one stack this feed is filtered to.
 *
 * The feed below lists terraform runs; this line answers the question those
 * runs do not: whether the stack currently agrees with its state and its
 * merged code. A stack the scan did not cover says so rather than staying
 * blank, which would read as clean. Spec: docs/specs/terraform-drift.md.
 *
 * Under the line, the scan's own words: why a stack is held out of the scan,
 * the failure that stopped it, and the resources behind the badge counts.
 * Without them every finding here starts a manual `inv tf.diff` to learn what
 * the scan already read.
 */
import { computed } from "vue";
import { useCatalogStore } from "@/stores/catalogStore";
import DriftBadge from "@/components/DriftBadge.vue";
import { driftBadges, formatTime, relativeTime } from "@/utils/format";

const props = defineProps({
  tenant: { type: String, default: "" },
  stack: { type: String, required: true },
});

const store = useCatalogStore();

const row = computed(() =>
  props.tenant
    ? store.driftForStack(props.tenant, props.stack)
    : store.driftStacks.find((entry) => entry.stack === props.stack) || null
);

const badges = computed(() => driftBadges(row.value));

const error = computed(() => row.value?.error || null);

const excludedReason = computed(() =>
  row.value?.drift_status === "skipped" ? row.value.skip_reason : null
);

const resourceGroups = computed(() =>
  [
    {
      kind: "infra",
      title: "Changed outside Arranger",
      resources: row.value?.drifted_resources || [],
    },
    {
      kind: "pending",
      title: "Merged, not deployed",
      resources: row.value?.changed_resources || [],
    },
  ].filter((group) => group.resources.length)
);

const scanRef = computed(() => shortRef(store.driftRun?.arranger_git_ref));

const deployedRef = computed(() => shortRef(row.value?.deployed_git_ref));

const scanTitle = computed(() =>
  row.value ? `Scanned ${formatTime(row.value.occurred_at)}` : ""
);

const deployedTitle = computed(() =>
  deployedRef.value === scanRef.value
    ? "The ref this stack was deployed from, the same one the scan planned against"
    : "The ref this stack was deployed from, older than the ref the scan planned against"
);

const scanRefTitle = "The arranger ref the scan itself ran on";

function shortRef(ref) {
  return ref ? String(ref).slice(0, 7) : null;
}
</script>
