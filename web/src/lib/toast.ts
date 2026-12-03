import { onBeforeUnmount, ref } from 'vue'

/** A short status message. A new one restarts the timer, so it isn't cut short by the previous one. */
export function useToast(ms = 2500) {
  const toast = ref('')
  let timer: ReturnType<typeof setTimeout> | undefined
  function flash(msg: string) {
    clearTimeout(timer)
    toast.value = msg
    timer = setTimeout(() => (toast.value = ''), ms)
  }
  onBeforeUnmount(() => clearTimeout(timer))
  return { toast, flash }
}
