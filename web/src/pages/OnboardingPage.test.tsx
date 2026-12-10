import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n, { resources } from '@/i18n'
import { demoUser, fakeApi, type ApiCall } from '@/test/fakeApi'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

function newUser() {
  return demoUser({
    display_name: 'Name From Google',
    enabled_sections: [],
    onboarding_completed_at: null,
  })
}

function saved(calls: ApiCall[]): unknown {
  return calls.find((call) => call.method === 'PATCH')?.body
}

describe('OnboardingPage', () => {
  it('walks through three steps and saves everything at the end', async () => {
    const calls = fakeApi(newUser())
    const user = userEvent.setup()
    renderRoute('/onboarding')

    const name = await screen.findByLabelText('Display name')
    expect(name).toHaveValue('Name From Google')
    await user.clear(name)
    await user.type(name, '  New Name ')
    await user.click(screen.getByRole('button', { name: 'Avatar 3' }))
    await user.click(screen.getByRole('button', { name: 'Next' }))

    expect(screen.getByText('Step 2 of 3')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Dark' }))
    expect(document.documentElement).toHaveClass('dark')
    await user.click(
      screen.getByRole('button', {
        name: resources.ru.translation.language.native,
      }),
    )
    expect(i18n.language).toBe('ru')
    await user.click(
      screen.getByRole('button', {
        name: resources.ru.translation.common.next,
      }),
    )

    // Nothing is preselected.
    const workouts = screen.getByRole('checkbox', {
      name: new RegExp(resources.ru.translation.sections.workouts.title),
    })
    expect(workouts).not.toBeChecked()
    await user.click(workouts)
    await user.click(
      screen.getByRole('button', {
        name: resources.ru.translation.onboarding.finish,
      }),
    )

    await waitFor(() => {
      expect(saved(calls)).toEqual({
        display_name: 'New Name',
        default_avatar: 'avatar_03',
        locale: 'ru',
        theme: 'dark',
        enabled_sections: ['workouts'],
        onboarding_completed: true,
      })
    })
    expect(
      await screen.findByRole('heading', {
        name: resources.ru.translation.home.title,
      }),
    ).toBeInTheDocument()
  })

  it('can be skipped and goes back a step', async () => {
    const calls = fakeApi(newUser())
    const user = userEvent.setup()
    renderRoute('/onboarding')

    await user.click(await screen.findByRole('button', { name: 'Next' }))
    await user.click(screen.getByRole('button', { name: 'Back' }))
    expect(screen.getByText('Step 1 of 3')).toBeInTheDocument()
    await user.clear(screen.getByLabelText('Display name'))
    await user.click(screen.getByRole('button', { name: 'Skip' }))

    await waitFor(() => {
      expect(saved(calls)).toEqual({
        locale: 'en',
        theme: 'system',
        enabled_sections: [],
        onboarding_completed: true,
      })
    })
    // No sections chosen: the home page suggests turning some on.
    expect(await screen.findByText('No sections yet')).toBeInTheDocument()
  })

  it('saves a free nickname chosen on the first step', async () => {
    const calls = fakeApi(newUser())
    const user = userEvent.setup()
    renderRoute('/onboarding')

    const field = await screen.findByLabelText('Nickname')
    expect(field).toHaveValue('demo_user')
    expect(
      screen.getByText(
        'Unique, so people can tell who is who. You can change it later in the profile.',
      ),
    ).toBeVisible()
    await user.clear(field)
    await user.type(field, 'My_Nick')
    expect(await screen.findByText('This nickname is free.')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Skip' }))

    await waitFor(() => {
      expect(saved(calls)).toMatchObject({ username: 'my_nick' })
    })
  })

  it('leaves out a nickname that is taken, so skipping still works', async () => {
    const calls = fakeApi(newUser())
    const user = userEvent.setup()
    renderRoute('/onboarding')

    const field = await screen.findByLabelText('Nickname')
    await user.clear(field)
    await user.type(field, 'taken_name')
    expect(await screen.findByText('This nickname is taken.')).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Skip' }))

    await waitFor(() => {
      expect(saved(calls)).toMatchObject({ onboarding_completed: true })
    })
    expect(saved(calls)).not.toHaveProperty('username')
  })

  it('unchecks a section again', async () => {
    const calls = fakeApi(newUser())
    const user = userEvent.setup()
    renderRoute('/onboarding')
    await user.click(await screen.findByRole('button', { name: 'Next' }))
    await user.click(screen.getByRole('button', { name: 'Next' }))
    const watchlist = screen.getByRole('checkbox', { name: /Watchlist/ })
    await user.click(watchlist)
    await user.click(watchlist)
    await user.click(screen.getByRole('button', { name: 'Finish' }))
    await waitFor(() => {
      expect(saved(calls)).toMatchObject({ enabled_sections: [] })
    })
  })

  it('keeps an uploaded avatar instead of sending a default one', async () => {
    const calls = fakeApi({ ...newUser(), avatar_url: '/api/v1/avatars/x' })
    const user = userEvent.setup()
    renderRoute('/onboarding')
    await user.click(await screen.findByRole('button', { name: 'Avatar 1' }))
    await user.click(screen.getByRole('button', { name: 'Skip' }))
    await waitFor(() => {
      expect(saved(calls)).not.toHaveProperty('default_avatar')
    })
  })

  it('shows an error when saving fails', async () => {
    fakeApi(newUser())
    const original = globalThis.fetch
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>((input, init) =>
        init?.method === 'PATCH'
          ? Promise.reject(new TypeError('offline'))
          : original(input, init),
      ),
    )
    const user = userEvent.setup()
    renderRoute('/onboarding')
    await user.click(await screen.findByRole('button', { name: 'Skip' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('errors.network'),
    )
  })

  it('is only for signed-in users who have not finished it', async () => {
    fakeApi(null)
    renderRoute('/onboarding')
    expect(
      await screen.findByRole('link', { name: 'Sign in with Google' }),
    ).toBeInTheDocument()
  })

  it('sends users who finished it to the portal', async () => {
    fakeApi(demoUser())
    renderRoute('/onboarding')
    expect(
      await screen.findByRole('heading', { name: 'Today' }),
    ).toBeInTheDocument()
  })
})
