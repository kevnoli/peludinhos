import { nextTick, onBeforeUnmount, onMounted, type Ref } from 'vue'

let openOverlays = 0
let previousOverflow = ''
/** Open overlays, newest last: only the top one keeps focus. */
const stack: Ref<HTMLElement | null>[] = []

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

/** Keeps Tab inside the top overlay (it is aria-modal, so the page behind is out of reach). */
function trapTab(e: KeyboardEvent) {
  if (e.key !== 'Tab') return
  const top = stack.at(-1)?.value
  const box = top?.closest<HTMLElement>('[aria-modal="true"]')
  if (!box) return
  const items = [...box.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((el) => el.offsetParent !== null)
  if (!items.length) return
  const first = items[0]
  const last = items[items.length - 1]
  const active = document.activeElement
  if (!box.contains(active)) {
    e.preventDefault()
    first.focus()
  } else if (e.shiftKey && (active === first || active === top)) {
    e.preventDefault()
    last.focus()
  } else if (!e.shiftKey && active === last) {
    e.preventDefault()
    first.focus()
  }
}

export function useOverlay(initialFocus: Ref<HTMLElement | null>) {
  let previousFocus: HTMLElement | null = null

  onMounted(() => {
    previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    if (openOverlays++ === 0) {
      previousOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
      document.addEventListener('keydown', trapTab)
    }
    stack.push(initialFocus)
    initialFocus.value?.focus({ preventScroll: true })
  })

  onBeforeUnmount(() => {
    stack.splice(stack.indexOf(initialFocus), 1)
    if (--openOverlays === 0) {
      document.body.style.overflow = previousOverflow
      document.removeEventListener('keydown', trapTab)
    }
    void nextTick(() => previousFocus?.focus({ preventScroll: true }))
  })
}
