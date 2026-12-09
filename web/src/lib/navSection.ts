import { computed } from 'vue'
import { useRoute } from 'vue-router'

export type NavSection = 'animals' | 'help' | 'bazaar' | 'finances'

/**
 * The main nav tab the current page belongs to, so the tab stays lit on every page under
 * it (an animal, a bazar item, their "Criar imagem", the bag...).
 */
export function useNavSection() {
  const route = useRoute()
  const under = (...prefixes: string[]) =>
    prefixes.some((p) => route.path === p || route.path.startsWith(`${p}/`))
  return computed<NavSection | null>(() => {
    if (route.path === '/' || under('/animais')) return 'animals'
    if (under('/ajude')) return 'help'
    if (under('/bazar', '/sacola')) return 'bazaar'
    if (under('/prestacao-de-contas')) return 'finances'
    return null
  })
}
