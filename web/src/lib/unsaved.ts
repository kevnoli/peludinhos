import { onBeforeUnmount, watchEffect } from 'vue'

/**
 * Forms with unsaved changes. A waiting app update is only applied (by
 * reloading) when this is empty, so an update never throws away typing.
 */
const dirty = new Set<symbol>()

export const hasUnsavedChanges = () => dirty.size > 0

/** Registers a form; `isDirty` is reactive (defaults to "always", e.g. an open sheet). */
export function useUnsaved(isDirty: () => boolean = () => true) {
  const key = Symbol('form')
  watchEffect(() => {
    if (isDirty()) dirty.add(key)
    else dirty.delete(key)
  })
  onBeforeUnmount(() => dirty.delete(key))
}
