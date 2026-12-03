/**
 * Service worker updates (spec §9). index.html comes from the precache, so a
 * new version arrives through sw.js. We check at launch and whenever the app
 * comes back to the foreground (a resumed iPhone app doesn't reload), and apply
 * a waiting update by reloading on the next route change, never while a form
 * has unsaved changes.
 */
import { nextTick } from 'vue'
import type { Router } from 'vue-router'
import { registerSW } from 'virtual:pwa-register'
import { hasUnsavedChanges } from '@/lib/unsaved'

export function setupPwa(router: Router) {
  if (!('serviceWorker' in navigator)) return
  let waiting = false
  let applying = false

  const updateSW = registerSW({
    onNeedRefresh() {
      waiting = true
    },
    onRegisteredSW(_url, registration) {
      if (!registration) return
      const check = () => registration.update().catch(() => undefined)
      check()
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') check()
      })
    },
  })

  router.afterEach((to, from) => {
    if (!waiting || applying || to.fullPath === from.fullPath) return
    // After the old page unmounts, so a form left behind no longer counts.
    nextTick(() => {
      if (hasUnsavedChanges()) return
      applying = true
      updateSW(true) // activates the new worker, then reloads on the new route
    })
  })
}
