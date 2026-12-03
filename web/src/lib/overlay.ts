import { nextTick, onBeforeUnmount, onMounted, type Ref } from 'vue'

let openOverlays = 0
let previousOverflow = ''

export function useOverlay(initialFocus: Ref<HTMLElement | null>) {
  let previousFocus: HTMLElement | null = null

  onMounted(() => {
    previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    if (openOverlays++ === 0) {
      previousOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
    }
    initialFocus.value?.focus({ preventScroll: true })
  })

  onBeforeUnmount(() => {
    if (--openOverlays === 0) document.body.style.overflow = previousOverflow
    void nextTick(() => previousFocus?.focus({ preventScroll: true }))
  })
}
