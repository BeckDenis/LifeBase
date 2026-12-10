/**
 * The one function every API request goes through (the generated client calls it).
 *
 * - Sends the session cookies (same origin: the dev server and Caddy proxy /api).
 * - When the access token has expired (401), refreshes the session once and retries.
 *   Refreshes are serialized, also across browser tabs: the backend rotates the refresh
 *   token on every use and revokes the session if a replaced token is presented again,
 *   so two parallel refreshes with the same cookie would sign the user out.
 * - Turns error responses into ApiError with the machine-readable code from the API.
 */
import type { ErrorCode, ErrorDetail } from './generated'

export const REFRESH_URL = '/api/v1/auth/refresh'
const REFRESH_LOCK = 'lifebase-session-refresh'

/** An error answer from the API: HTTP status plus the code clients translate. */
export class ApiError extends Error {
  readonly status: number
  readonly code: ErrorCode
  readonly details: ErrorDetail[]

  constructor(status: number, code: ErrorCode, details: ErrorDetail[] = []) {
    super(`API error ${status}: ${code}`)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

/** Tells the generated client which error type its hooks receive. */
export type ErrorType<Body> = ApiError & { body?: Body }

let refreshInProgress: Promise<boolean> | null = null

async function postRefresh(): Promise<boolean> {
  try {
    const response = await fetch(REFRESH_URL, {
      method: 'POST',
      credentials: 'same-origin',
    })
    return response.ok
  } catch {
    return false
  }
}

/** Refreshes the session; parallel callers share one request. */
export function refreshSession(): Promise<boolean> {
  refreshInProgress ??= (async () => {
    try {
      const locks = globalThis.navigator?.locks
      return locks
        ? await locks.request(REFRESH_LOCK, postRefresh)
        : await postRefresh()
    } finally {
      refreshInProgress = null
    }
  })()
  return refreshInProgress
}

function isErrorBody(
  body: unknown,
): body is { error: { code: ErrorCode; details?: ErrorDetail[] } } {
  if (typeof body !== 'object' || body === null || !('error' in body)) {
    return false
  }
  const error = body.error
  return (
    typeof error === 'object' &&
    error !== null &&
    'code' in error &&
    typeof error.code === 'string'
  )
}

async function toApiError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null)
  if (isErrorBody(body)) {
    return new ApiError(
      response.status,
      body.error.code,
      body.error.details ?? [],
    )
  }
  return new ApiError(response.status, 'http_error')
}

function send(url: string, init: RequestInit): Promise<Response> {
  return fetch(url, { ...init, credentials: 'same-origin' })
}

export async function http<T>(url: string, init: RequestInit = {}): Promise<T> {
  let response = await send(url, init)
  if (response.status === 401 && url !== REFRESH_URL) {
    if (await refreshSession()) {
      response = await send(url, init)
    }
  }
  if (!response.ok) {
    throw await toApiError(response)
  }
  // The response body is trusted to match the OpenAPI schema the client is
  // generated from (the backend validates its responses against it).
  if (response.status === 204) {
    // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- no body: the schema declares none
    return undefined as T
  }
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- body matches the schema, see above
  return (await response.json()) as T
}
