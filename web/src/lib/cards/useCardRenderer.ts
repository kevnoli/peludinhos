import { ref, type Ref } from 'vue'
import { FORMATS, type CardFormat } from './draw'

export const formats = Object.entries(FORMATS).map(([id, f]) => ({ id: id as CardFormat, label: f.label }))

/** Serialize canvas draws. Changes during a draw request one more pass with the latest inputs. */
export function useCardRenderer(draw: (stale: () => boolean) => Promise<void>, notice: Ref<string>) {
  const rendering = ref(false)
  let again = false
  async function redraw() {
    if (rendering.value) {
      again = true
      return
    }
    rendering.value = true
    try {
      do {
        again = false
        await draw(() => again)
      } while (again)
    } catch (e) {
      notice.value = (e as Error).message
    } finally {
      rendering.value = false
    }
  }
  return { rendering, redraw }
}
