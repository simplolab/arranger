import { ref } from "vue";

/** The sidebar row a path click asked to show. A new object every click. */
export const sidebarFocusRequest = ref(null);

export function focusSidebar(target) {
  sidebarFocusRequest.value = target ? { ...target } : null;
}
