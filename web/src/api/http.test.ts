import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, http, REFRESH_URL, refreshSession } from './http'

const ME = '/api/v1/auth/me'

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === 'string') {
    return input
  }
  return input instanceof URL ? input.href : input.url
}

const expired = () => json(401, { error: { code: 'not_authenticated' } })

let fetchMock: ReturnType<typeof vi.fn<typeof fetch>>

beforeEach(() => {
  fetchMock = vi.fn<typeof fetch>()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

function calledUrls(): string[] {
  return fetchMock.mock.calls.map(([input]) => urlOf(input))
}

describe('http', () => {
  it('returns the parsed body and sends the session cookies', async () => {
    fetchMock.mockResolvedValueOnce(json(200, { email: 'a@example.test' }))

    await expect(http(ME, { method: 'GET' })).resolves.toEqual({
      email: 'a@example.test',
    })
    expect(fetchMock).toHaveBeenCalledWith(ME, {
      method: 'GET',
      credentials: 'same-origin',
    })
  })

  it('returns undefined for an empty 204 answer', async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }))

    await expect(http('/api/v1/auth/logout')).resolves.toBeUndefined()
  })

  it('turns an error answer into ApiError with the code and details', async () => {
    const details = [{ loc: ['body', 'locale'], type: 'enum' }]
    fetchMock.mockResolvedValueOnce(
      json(422, { error: { code: 'validation_error', details } }),
    )

    const error: unknown = await http(ME).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 422,
      code: 'validation_error',
      details,
    })
  })

  it('uses http_error when the error answer is not in the API format', async () => {
    fetchMock.mockResolvedValueOnce(
      new Response('Bad gateway', { status: 502 }),
    )

    await expect(http(ME)).rejects.toMatchObject({
      status: 502,
      code: 'http_error',
      details: [],
    })
  })

  it('refreshes an expired session once and repeats the request', async () => {
    fetchMock
      .mockResolvedValueOnce(expired())
      .mockResolvedValueOnce(json(200, { ok: true }))
      .mockResolvedValueOnce(json(200, { email: 'a@example.test' }))

    await expect(http(ME)).resolves.toEqual({ email: 'a@example.test' })
    expect(calledUrls()).toEqual([ME, REFRESH_URL, ME])
    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({ method: 'POST' })
  })

  it('gives up with the original 401 when the refresh fails', async () => {
    fetchMock
      .mockResolvedValueOnce(expired())
      .mockResolvedValueOnce(
        json(401, { error: { code: 'not_authenticated' } }),
      )

    await expect(http(ME)).rejects.toMatchObject({
      status: 401,
      code: 'not_authenticated',
    })
    expect(calledUrls()).toEqual([ME, REFRESH_URL])
  })

  it('shares one refresh between parallel requests', async () => {
    // Until the refresh, every request is rejected; after it they succeed.
    let refreshed = false
    fetchMock.mockImplementation((input) => {
      if (urlOf(input) === REFRESH_URL) {
        refreshed = true
        return Promise.resolve(json(200, {}))
      }
      return Promise.resolve(refreshed ? json(200, { ok: 1 }) : expired())
    })

    await Promise.all([http(ME), http(ME), http(ME)])

    expect(calledUrls().filter((url) => url === REFRESH_URL)).toHaveLength(1)
  })

  it('does not try to refresh when the refresh request itself is rejected', async () => {
    fetchMock.mockResolvedValueOnce(expired())

    await expect(http(REFRESH_URL, { method: 'POST' })).rejects.toMatchObject({
      status: 401,
    })
    expect(calledUrls()).toEqual([REFRESH_URL])
  })
})

describe('refreshSession', () => {
  it('reports failure when the network is down', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))

    await expect(refreshSession()).resolves.toBe(false)
  })

  it('holds a browser lock so that tabs do not refresh at the same time', async () => {
    const request = vi.fn((_name: string, callback: () => Promise<boolean>) =>
      callback(),
    )
    vi.stubGlobal('navigator', { locks: { request } })
    fetchMock.mockResolvedValueOnce(json(200, {}))

    await expect(refreshSession()).resolves.toBe(true)
    expect(request).toHaveBeenCalledWith(
      'lifebase-session-refresh',
      expect.any(Function),
    )
  })
})
