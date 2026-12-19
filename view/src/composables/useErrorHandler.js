import { useToast } from "vue-toastification";

export function useErrorHandler() {
  const toast = useToast();

  function handleError(error, context = "Error") {
    const message = error?.message || String(error);
    console.error(context, error);
    toast.error(`${context}: ${message}`);
  }

  return { handleError };
}
