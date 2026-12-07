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
  /** A third choice between confirm and cancel ("Descartar e concluir"). */
  alternative?: string
}

/** What was picked; Esc and the backdrop count as cancel. */
export type Choice = 'confirm' | 'alternative' | 'cancel'

interface Pending extends ConfirmOptions {
  resolve: (choice: Choice) => void
}

/** The question on screen, rendered once by ConfirmDialog in App.vue. */
export const pending = shallowRef<Pending | null>(null)

/** Asks with up to three choices (set `alternative` for the third). */
export function choose(options: ConfirmOptions): Promise<Choice> {
  pending.value?.resolve('cancel')
  return new Promise((resolve) => {
    pending.value = { ...options, resolve }
  })
}

/** Asks in the app's own dialog (window.confirm looks foreign in the PWA). */
export const ask = async (options: ConfirmOptions) => (await choose(options)) === 'confirm'

export function answer(choice: Choice) {
  const p = pending.value
  pending.value = null
  p?.resolve(choice)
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
