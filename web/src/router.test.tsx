import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/i18n'
import { demoUser, fakeApi } from '@/test/fakeApi'
import { fakeWatchlists } from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

async function navigations() {
  return screen.findAllByRole('navigation', { name: 'Main navigation' })
}

describe('pages and navigation of a signed-in user', () => {
  it('shows the home summary with a card per enabled section', async () => {
    fakeApi(demoUser())
    renderRoute('/')
    expect(
      await screen.findByRole('heading', { name: 'Today' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Movies, series and anime to watch together.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Your program, sets, body weight and progress.'),
    ).toBeInTheDocument()
  })

  it('builds the side menu and the bottom tab bar from the enabled sections', async () => {
    fakeApi(demoUser({ enabled_sections: ['workouts'] }))
    renderRoute('/')
    for (const nav of await navigations()) {
      const names = within(nav)
        .getAllByRole('link')
        .map((link) => link.textContent)
      expect(names).toEqual(['Home', 'Workouts', 'Profile'])
    }
    expect(
      screen.queryByText('Movies, series and anime to watch together.'),
    ).not.toBeInTheDocument()
  })

  it('suggests enabling sections when none are on', async () => {
    fakeApi(demoUser({ enabled_sections: [] }))
    renderRoute('/')
    expect(await screen.findByText('No sections yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open profile' })).toHaveAttribute(
      'href',
      '/profile',
    )
  })

  it('moves between pages and marks the current one', async () => {
    fakeApi(demoUser())
    const user = userEvent.setup()
    renderRoute('/')
    const [side] = await navigations()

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
    fakeApi(demoUser(), fakeWatchlists([]))
    const user = userEvent.setup()
    renderRoute('/')
    await user.click(
      await screen.findByText('Movies, series and anime to watch together.'),
    )
    expect(
      await screen.findByRole('heading', { name: 'Watchlist' }),
    ).toBeInTheDocument()
  })

  it('opens the profile page', async () => {
    fakeApi(demoUser())
    renderRoute('/profile')
    expect(
      await screen.findByRole('heading', { name: 'Profile' }),
    ).toBeInTheDocument()
  })

  it('answers unknown addresses with a page that leads home', async () => {
    fakeApi(demoUser())
    const user = userEvent.setup()
    renderRoute('/no-such-page')
    await user.click(
      await screen.findByRole('link', { name: 'Go to the home page' }),
    )
    expect(screen.getByRole('heading', { name: 'Today' })).toBeInTheDocument()
  })

  it('saves the theme chosen in the header to the profile', async () => {
    const calls = fakeApi(demoUser())
    const user = userEvent.setup()
    renderRoute('/')
    const [toggle] = await screen.findAllByRole('button', { name: 'Theme' })
    await user.click(toggle)
    await user.click(await screen.findByRole('menuitemradio', { name: 'Dark' }))

    expect(document.documentElement).toHaveClass('dark')
    expect(calls).toContainEqual({
      method: 'PATCH',
      path: '/api/v1/auth/me',
      body: { theme: 'dark' },
    })
  })

  it('uses the theme from the profile', async () => {
    fakeApi(demoUser({ theme: 'dark' }))
    renderRoute('/')
    await screen.findByRole('heading', { name: 'Today' })
    expect(document.documentElement).toHaveClass('dark')
  })

  it('is translated', async () => {
    fakeApi(demoUser({ locale: 'ru' }))
    await i18n.changeLanguage('ru')
    renderRoute('/')
    const [side] = await screen.findAllByRole('navigation')
    expect(within(side).getAllByRole('link')).toHaveLength(4)
    expect(document.documentElement.lang).toBe('ru')
  })
})

describe('the session gate', () => {
  it('sends visitors to the welcome screen', async () => {
    fakeApi(null)
    renderRoute('/workouts')
    expect(
      await screen.findByRole('link', { name: 'Sign in with Google' }),
    ).toHaveAttribute('href', '/api/v1/auth/google/start')
  })

  it('shows why Google sign-in failed after the redirect home', async () => {
    fakeApi(null)
    renderRoute('/?sign_in_error=registration_closed&other=x')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('errors.registration_closed'),
    )
  })

  it('sends new users to onboarding', async () => {
    fakeApi(demoUser({ onboarding_completed_at: null }))
    renderRoute('/')
    expect(await screen.findByText('Step 1 of 3')).toBeInTheDocument()
  })

  it('shows only the cancel page when the account is pending deletion', async () => {
    fakeApi(demoUser({ deletion_scheduled_at: '2026-02-01T00:00:00Z' }))
    renderRoute('/workouts')
    expect(
      await screen.findByRole('heading', {
        name: 'Your account is scheduled for deletion',
      }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  })

  it('offers to retry when the server cannot be reached', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>(() => Promise.reject(new TypeError('offline'))),
    )
    const user = userEvent.setup()
    renderRoute('/')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      resourcesNetwork(),
    )
    fakeApi(demoUser())
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(
      await screen.findByRole('heading', { name: 'Today' }),
    ).toBeInTheDocument()
  })
})

function resourcesNetwork(): string {
  return i18n.t('errors.network')
}
