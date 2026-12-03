import { onBeforeUnmount, ref } from 'vue'

/** A short status message. A new one restarts the timer, so it isn't cut short by the previous one. */
export function useToast(ms = 2500) {
  const toast = ref('')
  let timer: ReturnType<typeof setTimeout> | undefined
  /** `long`: a message to read or copy from (e.g. a link), shown for 8 s. */
  function flash(msg: string, long = false) {
    clearTimeout(timer)
    toast.value = msg
    timer = setTimeout(() => (toast.value = ''), long ? 8000 : ms)
  }
  onBeforeUnmount(() => clearTimeout(timer))
  return { toast, flash }
}
