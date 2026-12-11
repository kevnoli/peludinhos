import { captureMessage, init } from '@sentry/vue'
import type { App } from 'vue'

// Error reports go to the API's tunnel (api/app/routers/monitoring.py), which
// sends them to GlitchTip with the real DSN, or drops them when it has none.
// This DSN only satisfies the SDK; the tunnel ignores it.
const PLACEHOLDER_DSN = 'https://public@peludinhos.invalid/1'

function withoutQuery(url: string): string {
  return url.split(/[?#]/)[0]
}

/** People's data (spec §7) stays out: no user, cookies, headers, bodies or query strings. */
export function startSentry(app: App): void {
  init({
    app,
    dsn: PLACEHOLDER_DSN,
    tunnel: '/api/monitoring/envelope',
    // The API refuses requests that change data without this header (CSRF, spec §3).
    transportOptions: { headers: { 'X-Requested-With': 'fetch' } },
    release: __APP_RELEASE__,
    environment: 'production',
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
    },
    beforeBreadcrumb(crumb) {
      const data = crumb.data
      for (const key of ['url', 'to', 'from']) {
        if (data && typeof data[key] === 'string') data[key] = withoutQuery(data[key])
      }
      return crumb
    },
    beforeSend(event) {
      if (event.request?.url) event.request.url = withoutQuery(event.request.url)
      delete event.request?.query_string
      return event
    },
  })
}

/** A handled error worth an alert, as a GlitchTip issue at level error. */
export function reportMessage(message: string, tags: Record<string, string>): void {
  captureMessage(message, { level: 'error', tags })
}
