import { vi } from 'vitest'
import type { UserResponse } from '@/api/generated'

/** A made-up signed-in user who finished onboarding and enabled every section. */
export function demoUser(changes: Partial<UserResponse> = {}): UserResponse {
  return {
    id: '00000000-0000-4000-8000-000000000001',
    email: 'demo@example.test',
    display_name: 'Demo User',
    username: 'demo_user',
    username_change_available_at: null,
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

export function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

/** A nickname another made-up user already has. */
export const TAKEN_USERNAME = 'taken_name'

export interface ApiCall {
  method: string
  path: string
  body: unknown
}

/** Answers a request another fake backend handles, or undefined to pass it on. */
export type FakeRoutes = (call: ApiCall) => Response | undefined

/**
 * Replaces fetch with a tiny in-memory backend for the profile endpoints, plus any
 * `routes` (for example a section's endpoints). `user: null` means nobody is signed in.
 * Returns the requests the page made.
 */
export function fakeApi(
  user: UserResponse | null,
  routes?: FakeRoutes,
): ApiCall[] {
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
      if (path.startsWith('/api/v1/auth/username-availability?')) {
        const username = new URL(path, 'http://site').searchParams.get(
          'username',
        )
        return json(200, { username, available: username !== TAKEN_USERNAME })
      }
      if (path === '/api/v1/auth/me' && method === 'PATCH') {
        if (
          body !== null &&
          typeof body === 'object' &&
          'username' in body &&
          body.username !== current.username
        ) {
          if (body.username === TAKEN_USERNAME) {
            return json(409, { error: { code: 'username_taken' } })
          }
          // After onboarding a change starts the 30-day wait, as in the API.
          if (current.onboarding_completed_at) {
            current = {
              ...current,
              username_change_available_at: '2026-02-01T00:00:00Z',
            }
          }
        }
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
      const answer = routes?.({ method, path, body })
      if (answer) {
        return answer
      }
      return json(404, { error: { code: 'not_found' } })
    }),
  )
  return calls
}
