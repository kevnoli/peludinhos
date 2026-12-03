import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/services/api'
import type { User } from '@/types/models'

/**
 * The session is the API's httpOnly cookie; the page only asks who it
 * belongs to (`/api/auth/me`). Nothing about it is kept in storage.
 */
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  let checking: Promise<void> | null = null

  const isAdmin = computed(() => user.value?.role === 'admin')
  const name = computed(() => user.value?.name ?? '')

  function set(u: User | null) {
    user.value = u
    api.setAdmin(u?.role === 'admin')
  }

  /** Once per app start; offline or failing, the visitor just browses as public. */
  function ensure() {
    checking ??= api
      .me()
      .then(set)
      .catch(() => set(null))
    return checking
  }

  async function login(email: string, password: string) {
    set(await api.login(email, password))
  }

  async function logout() {
    try {
      await api.logout()
    } finally {
      set(null)
    }
  }

  /** A 401 from an admin call: the session ended elsewhere. */
  function expired() {
    set(null)
  }

  return { user, isAdmin, name, ensure, login, logout, expired }
})
