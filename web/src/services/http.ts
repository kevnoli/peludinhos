import { reportUpstreamError } from '@/lib/monitoring'
import { ApiError } from './errors'
import { forgetAnimals } from './keptAnimals'

const SAFE = new Set(['GET', 'HEAD'])

/** FastAPI errors: `detail` is a string, or a list of validation errors. */
function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object' && 'message' in detail) return String(detail.message)
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((d) => String((d as { msg?: string }).msg ?? '').replace(/^Value error, /, ''))
      .filter(Boolean)
    if (msgs.length) return msgs.join(' ')
  }
  if (status === 401) return 'Sua sessão expirou. Entre de novo.'
  if (status === 403) return 'Sem permissão.'
  if (status === 404) return 'Não encontrado.'
  if (status === 413) return 'Arquivo maior que 20 MB.'
  if (status === 429) return 'Muitas tentativas. Espere um minuto.'
  return 'Algo deu errado. Tente de novo.'
}

/**
 * Same-origin JSON calls. The session is an httpOnly cookie, so nothing is
 * stored in the page. Writes carry `X-Requested-With` (CSRF, spec §3).
 */
export async function http<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (!SAFE.has(method)) headers['X-Requested-With'] = 'fetch'
  let payload: BodyInit | undefined
  if (body instanceof FormData) payload = body
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  let res: Response
  try {
    res = await fetch(path, { method, headers, body: payload, credentials: 'same-origin', cache: 'no-store' })
  } catch {
    throw new ApiError('Sem conexão. Tente de novo.', 0)
  } finally {
    // Even without an answer, the write may have happened.
    if (!SAFE.has(method)) forgetAnimals()
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    if (res.status === 401 && path.startsWith('/api/admin/'))
      window.dispatchEvent(new Event('session-expired'))
    // The API marks all its responses (api/app/main.py) and reports its own
    // errors. A 5xx without the mark came from something in between, like the proxy.
    if (res.status >= 500 && res.headers.get('X-Peludinhos-API') !== '1') {
      reportUpstreamError(method, path, res.status)
    }
    const detail = (data as { detail?: unknown } | null)?.detail
    const structured = detail && typeof detail === 'object' && !Array.isArray(detail) ? detail : null
    throw new ApiError(
      errorMessage(data, res.status),
      res.status,
      structured as Record<string, unknown> | null,
    )
  }
  return data as T
}
