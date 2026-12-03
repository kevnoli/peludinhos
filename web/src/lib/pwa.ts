/**
 * Service worker updates (spec §9). index.html comes from the precache, so a
 * new version arrives through sw.js. We check at launch and whenever the app
 * comes back to the foreground (a resumed iPhone app doesn't reload). Each
 * tab reloads after its worker changes, on its next route change without a draft.
 */
import { nextTick } from 'vue'
import type { Router } from 'vue-router'
import { hasUnsavedChanges } from '@/lib/unsaved'

export function setupPwa(router: Router) {
  if (import.meta.env.DEV || !('serviceWorker' in navigator)) return
  const workers = navigator.serviceWorker
  let controller = workers.controller
  let reloadPending = false

  // First installation needs no reload. A new controller leaves the open page intact.
  workers.addEventListener('controllerchange', () => {
    const previous = controller
    controller = workers.controller
    if (previous && controller && previous !== controller) reloadPending = true
  })

  workers
    .register('/sw.js')
    .then((registration) => {
      const check = () => registration.update().catch(() => undefined)
      void check()
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') void check()
      })
    })
    .catch(() => undefined)

  router.afterEach((to, from) => {
    if (!reloadPending || to.fullPath === from.fullPath) return
    // After the old page unmounts, so a form left behind no longer counts.
    nextTick(() => {
      if (!hasUnsavedChanges()) window.location.reload()
    })
  })
}
