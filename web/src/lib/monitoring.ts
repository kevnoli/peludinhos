import type { App } from 'vue'

type Reporter = (message: string, tags: Record<string, string>) => void

let report: Reporter | null = null

/** Error reports for GlitchTip (lib/sentry.ts), loaded after the app mounts
 * to keep the SDK (~40 KB) off the first load. Production builds only. */
export async function setupMonitoring(app: App): Promise<void> {
  if (!import.meta.env.PROD) return
  const { startSentry, reportMessage } = await import('./sentry')
  startSentry(app)
  report = reportMessage
}

/**
 * A 5xx that did not come from the API: the proxy (or anything between the
 * browser and the API) answered in its place, so the API's own GlitchTip
 * reports never see it. Only the method, path without query, and status go.
 * Dropped before the SDK loads.
 */
export function reportUpstreamError(method: string, path: string, status: number): void {
  const route = safePath(path)
  report?.(`${method} ${route} → ${status} fora da API`, { http_status: String(status), method })
}

export function safePath(url: string): string {
  return url.split(/[?#]/)[0].replace(/(\/(?:api\/auth\/invites|convite)\/)[^/]+/g, '$1redacted')
}
