import { vi } from 'vitest'
import type { UserResponse } from '@/api/generated'

/** A made-up signed-in user who finished onboarding and enabled every section. */
export function demoUser(changes: Partial<UserResponse> = {}): UserResponse {
  return {
    id: '00000000-0000-4000-8000-000000000001',
    email: 'demo@example.test',
    display_name: 'Demo User',
    locale: 'en',
    role: 'user',
    theme: 'system',
    default_avatar: null,
    avatar_url: null,
    enabled_sections: ['watchlist', 'workouts'],
    onboarding_completed_at: '2026-01-01T00:00:00Z',
    deletion_scheduled_at: null,
    updated_at: '2026-01-01T00:00:00Z',
    ...changes,
  }
}

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export interface ApiCall {
  method: string
  path: string
  body: unknown
}

/**
 * Replaces fetch with a tiny in-memory backend for the profile endpoints.
 * `user: null` means nobody is signed in. Returns the requests the page made.
 */
export function fakeApi(user: UserResponse | null): ApiCall[] {
  const calls: ApiCall[] = []
  let current = user
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input, init) => {
      const path =
        typeof input === 'string'
          ? input
          : input instanceof URL
            ? input.href
            : input.url
      const method = init?.method ?? 'GET'
      const body: unknown =
        typeof init?.body === 'string' ? JSON.parse(init.body) : null
      calls.push({ method, path, body })
      if (path === '/api/v1/auth/logout') {
        current = null
        return new Response(null, { status: 204 })
      }
      if (current === null) {
        return json(401, { error: { code: 'not_authenticated' } })
      }
      if (path === '/api/v1/auth/me' && method === 'PATCH') {
        // A chosen default picture replaces an uploaded one, as in the API.
        if (
          body !== null &&
          typeof body === 'object' &&
          'default_avatar' in body
        ) {
          current = { ...current, avatar_url: null }
        }
        // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a ProfileUpdate
        const { onboarding_completed, ...changes } = body as Partial<
          UserResponse & { onboarding_completed: boolean }
        >
        current = {
          ...current,
          ...changes,
          ...(onboarding_completed
            ? { onboarding_completed_at: '2026-01-02T00:00:00Z' }
            : {}),
        }
        return json(200, current)
      }
      if (path === '/api/v1/auth/me/avatar' && method === 'PUT') {
        current = {
          ...current,
          avatar_url: '/api/v1/avatars/uploaded',
          default_avatar: null,
        }
        return json(200, current)
      }
      if (path === '/api/v1/auth/me/avatar' && method === 'DELETE') {
        current = { ...current, avatar_url: null }
        return json(200, current)
      }
      if (path === '/api/v1/auth/me/deletion' && method === 'POST') {
        current = null
        return json(200, { deletion_scheduled_at: '2026-02-01T12:00:00Z' })
      }
      if (path === '/api/v1/auth/me/deletion' && method === 'DELETE') {
        current = { ...current, deletion_scheduled_at: null }
        return json(200, current)
      }
      if (path === '/api/v1/auth/me') {
        return json(200, current)
      }
      return json(404, { error: { code: 'not_found' } })
    }),
  )
  return calls
}
