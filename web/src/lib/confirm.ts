import { shallowRef } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useUnsaved } from '@/lib/unsaved'

export interface ConfirmOptions {
  title: string
  message?: string
  /** Label of the confirming button. */
  confirm: string
  cancel?: string
  /** Coral confirm button, for things that delete or discard. */
  danger?: boolean
}

interface Pending extends ConfirmOptions {
  resolve: (ok: boolean) => void
}

/** The question on screen, rendered once by ConfirmDialog in App.vue. */
export const pending = shallowRef<Pending | null>(null)

/** Asks in the app's own dialog (window.confirm looks foreign in the PWA). */
export function ask(options: ConfirmOptions): Promise<boolean> {
  pending.value?.resolve(false)
  return new Promise((resolve) => {
    pending.value = { ...options, resolve }
  })
}

export function answer(ok: boolean) {
  const p = pending.value
  pending.value = null
  p?.resolve(ok)
}

export const askDiscard = () =>
  ask({
    title: 'Descartar alterações?',
    message: 'O que você preencheu não foi salvo.',
    confirm: 'Descartar',
    cancel: 'Continuar editando',
    danger: true,
  })

/** A page form: holds app updates while dirty and asks before leaving the page. */
export function useLeaveGuard(isDirty: () => boolean) {
  useUnsaved(isDirty)
  onBeforeRouteLeave(() => (isDirty() ? askDiscard() : true))
}
