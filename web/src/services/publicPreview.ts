// One short-lived summary per screen, scoped to this document. A failed
// refresh must never turn a previous visit into an offline fallback.
export function publicPreview<T>() {
  let last: { value: T; time: number } | undefined
  return {
    read() {
      return last && performance.now() - last.time < 60_000 ? last.value : null
    },
    save(value: T) {
      last = { value, time: performance.now() }
    },
    clear() {
      last = undefined
    },
  }
}
