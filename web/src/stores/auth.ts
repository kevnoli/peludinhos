import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/services/api'

const KEY = 'peludinhos.auth'

function load(): { token: string; name: string } | null {
  try {
    const raw = sessionStorage.getItem(KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const session = ref(load())
  if (session.value) api.setToken(session.value.token)

  const isAdmin = computed(() => session.value !== null)
  const name = computed(() => session.value?.name ?? '')

  async function login(password: string) {
    const s = await api.login(password)
    session.value = s
    api.setToken(s.token)
    try {
      sessionStorage.setItem(KEY, JSON.stringify(s))
    } catch {
      /* private mode */
    }
  }

  function logout() {
    session.value = null
    api.setToken(null)
    try {
      sessionStorage.removeItem(KEY)
    } catch {
      /* ignore */
    }
  }

  return { isAdmin, name, login, logout }
})
