import { act, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import i18n, { resources } from './i18n'
import { renderWithProviders } from './test/render'

beforeEach(() => {
  // Not signed in: the profile request is rejected.
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(() =>
      Promise.resolve(new Response(null, { status: 401 })),
    ),
  )
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('App', () => {
  it('shows the portal name and the tagline in the current language', async () => {
    renderWithProviders(<App />)
    expect(
      screen.getByRole('heading', { name: 'LifeBase' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Your personal portal: watchlists and workouts'),
    ).toBeInTheDocument()

    await act(() => i18n.changeLanguage('ru'))
    expect(
      screen.getByText(resources.ru.translation.app.tagline),
    ).toBeInTheDocument()
  })
})
