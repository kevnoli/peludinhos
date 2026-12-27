import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/services/api'
import { ApiError } from '@/services/errors'
import { forgetAnimals } from '@/services/keptAnimals'
import type { User } from '@/types/models'

/**
 * The session is the API's httpOnly cookie; the page only asks who it
 * belongs to (`/api/auth/me`). Only the cookie can end it, and only the server
 * can clear the cookie: a logout made offline is remembered on this device
 * (no session data, just a flag) and finished as soon as there's a connection.
 */
const PENDING_LOGOUT = 'peludinhos:logout-pendente'

function pendingLogout(): boolean {
  try {
    return localStorage.getItem(PENDING_LOGOUT) === '1'
  } catch {
    return false
  }
}

function setPendingLogout(on: boolean) {
  try {
    if (on) localStorage.setItem(PENDING_LOGOUT, '1')
    else localStorage.removeItem(PENDING_LOGOUT)
  } catch {
    /* storage blocked: the logout just can't be retried later */
  }
}

/** Ends the server session; false if it couldn't (offline, server error). */
async function serverLogout(): Promise<boolean> {
  try {
    await api.logout()
  } catch (e) {
    // 401: the session is already gone. Anything else: keep trying.
    if (!(e instanceof ApiError && e.status === 401)) return false
  }
  setPendingLogout(false)
  return true
}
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
    checking ??= (async () => {
      // A logout from offline that hasn't reached the server yet: finish it first.
      if (pendingLogout() && !(await serverLogout())) return set(null)
      set(await api.me())
    })().catch(() => set(null))
    return checking
  }

  // Back online with a logout still pending: send it now.
  window.addEventListener('online', () => {
    if (pendingLogout()) void serverLogout()
  })
  // Logged out in another tab: this one has no session left either.
  window.addEventListener('storage', (e) => {
    if (e.key === PENDING_LOGOUT) forgetAnimals()
  })

  async function login(email: string, password: string) {
    set(await api.login(email, password))
    // The new session replaces the old one; don't end it on the next start.
    setPendingLogout(false)
  }

  /** Creates an admin account from an invite link; the new admin is logged in. */
  async function register(token: string, name: string, email: string, password: string) {
    set(await api.register({ token, name, email, password }))
    setPendingLogout(false)
  }

  /** Logs out here at once; offline, the server is told once there's a connection. */
  async function logout() {
    setPendingLogout(true)
    set(null)
    await serverLogout()
  }

  /** A 401 from an admin call: the session ended elsewhere. */
  function expired() {
    set(null)
  }

  return { user, isAdmin, name, ensure, login, register, logout, expired }
})
