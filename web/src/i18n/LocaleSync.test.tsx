import { waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '../test/render'
import i18n from '.'
import { LocaleSync } from './LocaleSync'

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('LocaleSync', () => {
  it('switches to the language from the profile after sign-in', async () => {
    fetchMock.mockResolvedValue(
      json(200, {
        id: '1',
        email: 'a@example.test',
        display_name: 'A',
        locale: 'ru',
        role: 'user',
        onboarding_completed_at: '2026-01-01T00:00:00Z',
      }),
    )

    renderWithProviders(<LocaleSync />)

    await waitFor(() => {
      expect(i18n.language).toBe('ru')
    })
  })

  it('keeps the chosen language while onboarding is not finished', async () => {
    fetchMock.mockResolvedValue(
      json(200, {
        id: '1',
        email: 'a@example.test',
        display_name: 'A',
        locale: 'ru',
        role: 'user',
        onboarding_completed_at: null,
      }),
    )

    renderWithProviders(<LocaleSync />)

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalled()
    })
    expect(i18n.language).toBe('en')
  })

  it('keeps the browser language when nobody is signed in', async () => {
    fetchMock.mockResolvedValue(
      json(401, { error: { code: 'not_authenticated' } }),
    )

    renderWithProviders(<LocaleSync />)

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalled()
    })
    expect(i18n.language).toBe('en')
  })
})
