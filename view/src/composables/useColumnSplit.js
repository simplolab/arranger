import { computed, onUnmounted, ref } from "vue";

export const SPLIT_MIN = 28;
export const SPLIT_MAX = 72;
const SPLIT_DEFAULT = 47;

function clampSplit(percent) {
  return Math.min(SPLIT_MAX, Math.max(SPLIT_MIN, percent));
}

/**
 * Two-column page split: drag to resize, double-click to reset,
 * remember in this browser. One owner for environment and service pages.
 */
export function useColumnSplit(storageKey) {
  const splitEl = ref(null);
  const leftPercent = ref(readSplitPercent(storageKey));
  const resizing = ref(false);
  let splitMove = null;
  let splitUp = null;

  const splitStyle = computed(() => ({
    "--split-left": `${leftPercent.value}fr`,
    "--split-right": `${100 - leftPercent.value}fr`,
  }));

  function saveSplitPercent() {
    try {
      localStorage.setItem(storageKey, String(leftPercent.value));
    } catch {
      /* private mode */
    }
  }

  function stopSplitResize() {
    if (!resizing.value) return;
    resizing.value = false;
    saveSplitPercent();
    if (splitMove) window.removeEventListener("pointermove", splitMove);
    if (splitUp) window.removeEventListener("pointerup", splitUp);
    splitMove = null;
    splitUp = null;
  }

  function startSplitResize(event) {
    event.preventDefault();
    resizing.value = true;
    splitMove = (moveEvent) => {
      const box = splitEl.value?.getBoundingClientRect();
      if (!box?.width) return;
      leftPercent.value = clampSplit(((moveEvent.clientX - box.left) / box.width) * 100);
    };
    splitUp = () => stopSplitResize();
    window.addEventListener("pointermove", splitMove);
    window.addEventListener("pointerup", splitUp);
  }

  function resetSplit() {
    leftPercent.value = SPLIT_DEFAULT;
    saveSplitPercent();
  }

  function nudgeSplit(delta) {
    leftPercent.value = clampSplit(leftPercent.value + delta);
    saveSplitPercent();
  }

  onUnmounted(stopSplitResize);

  return {
    splitEl,
    leftPercent,
    resizing,
    splitStyle,
    startSplitResize,
    resetSplit,
    nudgeSplit,
  };
}

function readSplitPercent(storageKey) {
  try {
    const raw = Number(localStorage.getItem(storageKey));
    if (Number.isFinite(raw)) return clampSplit(raw);
  } catch {
    /* private mode */
  }
  return SPLIT_DEFAULT;
}
