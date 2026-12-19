<template>
  <span
    class="rounded-md px-2 py-0.5 font-medium"
    :class="[STYLES[badge.kind] || STYLES.error, compact ? 'text-[10px]' : 'text-[11px]']"
    :title="badge.title"
  >
    {{ badge.label }}
  </span>
</template>

<script setup>
/**
 * One finding of the nightly terraform drift scan.
 *
 * Violet, never red or amber: the lamp colours belong to the last mutating
 * operation and a read-only scan must not touch them. Solid is changed
 * outside (an incident), pale is not deployed (work in progress).
 *
 * `sync` is the one green, and it is a badge rather than a dot for the same
 * reason: it says the scan looked and found nothing, which no lamp state says.
 * `skipped` is the palest of all: the scan never looked, and the badge exists
 * so that stack does not read as one nobody has ever deployed.
 *
 * `error` is the one rose, and pale rather than the solid red of a failed
 * deploy: a scan that could not answer is a gap in the report, not an incident
 * in the infrastructure. It stayed slate long enough to read as another shade
 * of "nothing to see", which is exactly what it is not.
 */
const STYLES = {
  infra: "bg-violet-600 text-white",
  pending: "bg-violet-50 text-violet-700 ring-1 ring-violet-200",
  error: "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
  sync: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
  skipped: "border border-dashed border-slate-300 bg-white text-slate-400",
};

defineProps({
  /** One entry from `driftBadges()`: `{ kind, label, title }`. */
  badge: { type: Object, required: true },
  compact: { type: Boolean, default: false },
});
</script>
