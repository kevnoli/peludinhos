import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

const KEY = 'peludinhos:bazar-sacola'

function read(): string[] {
  try {
    const ids = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(ids) ? ids.filter((i) => typeof i === 'string') : []
  } catch {
    return []
  }
}

/**
 * The visitor's bazar bag: only item ids, kept in this browser. Names, prices and
 * statuses always come fresh from the API, so a sold item never goes in a message.
 */
export const useBazaarCartStore = defineStore('bazaarCart', () => {
  const ids = ref<string[]>(read())
  watch(
    ids,
    (v) => {
      try {
        localStorage.setItem(KEY, JSON.stringify(v))
      } catch {
        /* private mode: the bag lasts for this visit */
      }
    },
    { deep: true },
  )
  // Another tab changed the bag.
  window.addEventListener('storage', (e) => {
    if (e.key === KEY) ids.value = read()
  })

  const count = computed(() => ids.value.length)
  const has = (id: string) => ids.value.includes(id)
  const add = (id: string) => {
    if (!has(id)) ids.value.push(id)
  }
  const remove = (id: string) => {
    ids.value = ids.value.filter((i) => i !== id)
  }
  const keepOnly = (alive: string[]) => {
    ids.value = ids.value.filter((i) => alive.includes(i))
  }
  const clear = () => {
    ids.value = []
  }

  return { ids, count, has, add, remove, keepOnly, clear }
})
