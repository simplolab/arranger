<template>
  <span class="inline-flex align-middle">
    <button
      ref="buttonEl"
      type="button"
      class="info-tip-button inline-flex h-4 w-4 items-center justify-center rounded-full text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
      :class="{ 'text-blue-600': pinned }"
      :aria-label="label"
      :aria-expanded="open"
      @mouseenter="onEnter"
      @mouseleave="onLeave"
      @focus="onEnter"
      @blur="onLeave"
      @click="onClick"
    >
      <svg viewBox="0 0 20 20" fill="currentColor" class="h-4 w-4" aria-hidden="true">
        <path
          fill-rule="evenodd"
          d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a.75.75 0 000 1.5h.253a.25.25 0 01.244.304l-.459 2.066A1.75 1.75 0 0010.747 15H11a.75.75 0 000-1.5h-.253a.25.25 0 01-.244-.304l.459-2.066A1.75 1.75 0 009.253 9H9z"
          clip-rule="evenodd"
        />
      </svg>
    </button>
    <div ref="panelEl" popover="manual" class="info-tip-panel" role="note" @toggle="onToggle">
      <slot />
    </div>
  </span>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";

defineProps({
  label: { type: String, default: "What this shows and how it is counted" },
});

const buttonEl = ref(null);
const panelEl = ref(null);
const open = ref(false);
const pinned = ref(false);

const WIDTH = 352;
const GAP = 6;
const MARGIN = 8;

/** The popover lives in the top layer, so no card's overflow can clip it. */
function place() {
  const button = buttonEl.value;
  const panel = panelEl.value;
  if (!button || !panel) return;
  const rect = button.getBoundingClientRect();
  const width = Math.min(WIDTH, window.innerWidth - MARGIN * 2);
  const left = Math.max(MARGIN, Math.min(rect.left, window.innerWidth - width - MARGIN));
  panel.style.width = `${width}px`;
  panel.style.left = `${left}px`;
  panel.style.top = `${rect.bottom + GAP}px`;
}

function show() {
  if (open.value) return;
  place();
  panelEl.value?.showPopover();
}

function hide() {
  if (open.value) panelEl.value?.hidePopover();
}

function onToggle(event) {
  open.value = event.newState === "open";
  if (open.value) {
    document.addEventListener("pointerdown", onOutside, true);
    document.addEventListener("keydown", onKey, true);
  } else {
    pinned.value = false;
    stopListening();
  }
}

// A manual popover is not light-dismissed, so a click on the icon is only
// ever the icon's own click handler; outside clicks and Esc are closed here.
function onOutside(event) {
  const target = event.target;
  if (buttonEl.value?.contains(target) || panelEl.value?.contains(target)) return;
  hide();
}

function onKey(event) {
  if (event.key === "Escape") hide();
}

function stopListening() {
  document.removeEventListener("pointerdown", onOutside, true);
  document.removeEventListener("keydown", onKey, true);
}

onBeforeUnmount(stopListening);

function onEnter() {
  show();
}

function onLeave() {
  if (!pinned.value) hide();
}

function onClick() {
  if (open.value && pinned.value) {
    hide();
    return;
  }
  pinned.value = true;
  show();
}
</script>

<style scoped>
.info-tip-panel {
  position: fixed;
  inset: auto;
  margin: 0;
  max-height: min(70vh, 28rem);
  overflow-y: auto;
  border: 1px solid var(--color-slate-200);
  border-radius: 0.75rem;
  background: var(--color-white);
  padding: 0.625rem 0.875rem;
  font-size: 0.8125rem;
  line-height: 1.4;
  font-weight: 400;
  text-transform: none;
  letter-spacing: normal;
  color: var(--color-slate-600);
  box-shadow: 0 8px 24px rgb(15 23 42 / 0.12);
}
.info-tip-panel :deep(p + p) {
  margin-top: 0.4rem;
}
</style>
