<template>
  <span class="inline-flex min-w-0 max-w-full items-center gap-1" :class="iconOnly ? 'shrink-0' : ''">
    <span v-if="!iconOnly" class="min-w-0 truncate"><slot>{{ value }}</slot></span>
    <button
      type="button"
      class="pointer-events-auto inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-slate-400 hover:bg-slate-100 hover:text-slate-700"
      :class="copied ? 'text-emerald-600 hover:text-emerald-700' : failed ? 'text-red-600 hover:text-red-700' : ''"
      :title="copied ? 'Copied' : failed ? 'Copy failed' : 'Copy'"
      :aria-label="copied ? 'Copied' : `Copy ${value}`"
      @click.stop="copy"
    >
      <svg v-if="copied" class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path
          fill-rule="evenodd"
          d="M16.7 5.3a1 1 0 010 1.4l-7.2 7.2a1 1 0 01-1.4 0L3.3 9.1a1 1 0 011.4-1.4l4.1 4.1 6.5-6.5a1 1 0 011.4 0z"
          clip-rule="evenodd"
        />
      </svg>
      <svg v-else class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
        <rect x="7" y="7" width="9" height="9" rx="1.5" />
        <path d="M5 13H4.5A1.5 1.5 0 013 11.5v-7A1.5 1.5 0 014.5 3h7A1.5 1.5 0 0113 4.5V5" />
      </svg>
    </button>
    <span class="sr-only" role="status">{{ copied ? "Copied" : failed ? "Copy failed" : "" }}</span>
  </span>
</template>

<script setup>
import { ref } from "vue";

const props = defineProps({
  value: { type: String, required: true },
  iconOnly: { type: Boolean, default: false },
});

const copied = ref(false);
const failed = ref(false);
let timer = 0;

function showOutcome(ok) {
  copied.value = ok;
  failed.value = !ok;
  window.clearTimeout(timer);
  timer = window.setTimeout(() => {
    copied.value = false;
    failed.value = false;
  }, 1500);
}

async function copy() {
  try {
    await navigator.clipboard.writeText(props.value);
    showOutcome(true);
  } catch (error) {
    console.error("clipboard write failed", error);
    showOutcome(false);
  }
}
</script>
