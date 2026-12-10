import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/i18n'
import { renderRoute } from '@/test/render'

beforeEach(() => {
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

describe('pages and navigation', () => {
  it('shows the home summary with a card per section', () => {
    renderRoute('/')
    expect(screen.getByRole('heading', { name: 'Today' })).toBeInTheDocument()
    expect(
      screen.getByText('Movies, series and anime to watch together.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Your program, sets, body weight and progress.'),
    ).toBeInTheDocument()
  })

  it('has the same links in the side menu and the bottom tab bar', () => {
    renderRoute('/')
    const [side, tabs] = screen.getAllByRole('navigation', {
      name: 'Main navigation',
    })
    for (const nav of [side, tabs]) {
      const names = within(nav)
        .getAllByRole('link')
        .map((link) => link.textContent)
      expect(names).toEqual(['Home', 'Watchlist', 'Workouts', 'Profile'])
    }
  })

  it('moves between pages and marks the current one', async () => {
    const user = userEvent.setup()
    renderRoute('/')
    const [side] = screen.getAllByRole('navigation', {
      name: 'Main navigation',
    })

    await user.click(within(side).getByRole('link', { name: 'Workouts' }))

    expect(
      screen.getByRole('heading', { name: 'Workouts' }),
    ).toBeInTheDocument()
    expect(screen.getByText('This page is coming soon.')).toBeInTheDocument()
    expect(
      within(side).getByRole('link', { name: 'Workouts' }),
    ).toHaveAttribute('aria-current', 'page')
  })

  it('opens a section from its home card', async () => {
    const user = userEvent.setup()
    renderRoute('/')
    await user.click(
      screen.getByText('Movies, series and anime to watch together.'),
    )
    expect(
      screen.getByRole('heading', { name: 'Watchlist' }),
    ).toBeInTheDocument()
  })

  it('has a placeholder profile page', () => {
    renderRoute('/profile')
    expect(screen.getByRole('heading', { name: 'Profile' })).toBeInTheDocument()
  })

  it('answers unknown addresses with a page that leads home', async () => {
    const user = userEvent.setup()
    renderRoute('/no-such-page')
    expect(
      screen.getByRole('heading', { name: 'Page not found' }),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Go to the home page' }))
    expect(screen.getByRole('heading', { name: 'Today' })).toBeInTheDocument()
  })

  it('is translated', async () => {
    await i18n.changeLanguage('ru')
    renderRoute('/')
    const [side] = screen.getAllByRole('navigation')
    expect(within(side).getAllByRole('link')).toHaveLength(4)
    expect(document.documentElement.lang).toBe('ru')
  })
})
