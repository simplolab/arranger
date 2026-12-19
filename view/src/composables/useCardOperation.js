import { computed, watch } from "vue";
import { operationSummary } from "@/utils/operationSummary";
import { cardOperationTo } from "@/utils/cardStatus";

/**
 * `?op=` on a card: that operation sits first in the card's own list, marked and open,
 * whatever the day window. FAILED on the first line links here.
 */
export function useCardOperation(route, store, operations) {
  const focusId = computed(() => {
    const value = route.query.op;
    if (Array.isArray(value)) return value[0] || "";
    return typeof value === "string" ? value : "";
  });

  watch(focusId, (id) => store.loadFocusedOperation(id || null), { immediate: true });

  const focusedRow = computed(() => {
    const row = operationSummary(store.focusedOperation);
    return row && row.operation_id === focusId.value ? row : null;
  });

  const listed = computed(() => {
    const page = operations.value || [];
    const row = focusedRow.value;
    if (!row) return page;
    return [row, ...page.filter((op) => op.operation_id !== row.operation_id)];
  });

  /** `iso` is when that operation ran; the card's window widens to reach it. */
  function operationTo(operationId, iso = "") {
    return cardOperationTo(route, operationId, iso);
  }

  return { focusId, listed, operationTo };
}
