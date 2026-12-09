import type { App } from 'vue'

/** Error reports for GlitchTip (lib/sentry.ts), loaded after the app mounts
 * to keep the SDK (~40 KB) off the first load. Production builds only. */
export async function setupMonitoring(app: App): Promise<void> {
  if (!import.meta.env.PROD) return
  const { startSentry } = await import('./sentry')
  startSentry(app)
}
