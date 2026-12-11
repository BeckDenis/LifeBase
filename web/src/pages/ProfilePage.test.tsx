import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n, { resources } from '@/i18n'
import { AVATAR_MAX_BYTES } from '@/profile/limits'
import { demoUser, fakeApi, TAKEN_USERNAME, type ApiCall } from '@/test/fakeApi'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

function changes(calls: ApiCall[], method = 'PATCH'): unknown[] {
  return calls
    .filter(
      (call) =>
        call.method === method && call.path.startsWith('/api/v1/auth/me'),
    )
    .map((call) => call.body)
}

async function openProfile(user = demoUser()) {
  const calls = fakeApi(user)
  const events = userEvent.setup()
  renderRoute('/profile')
  await screen.findByRole('heading', { name: 'Name, nickname and avatar' })
  return { calls, events }
}

/** The form around a field: the name and the nickname each have a Save button. */
function formOf(label: string): HTMLElement {
  const form = screen.getByLabelText(label).closest('form')
  if (!form) {
    throw new Error(`no form around ${label}`)
  }
  return form
}

function picture(name: string, size: number): File {
  const file = new File(['x'], name, { type: 'image/png' })
  Object.defineProperty(file, 'size', { value: size })
  return file
}

describe('ProfilePage', () => {
  it('credits TMDB as the source of movie data', async () => {
    await openProfile()
    expect(screen.getByRole('img', { name: 'TMDB' })).toBeInTheDocument()
    expect(
      screen.getByText(/uses TMDB and the TMDB APIs but is not endorsed/),
    ).toBeInTheDocument()
  })

  it('saves a new name with its button', async () => {
    const { calls, events } = await openProfile()
    const save = within(formOf('Display name')).getByRole('button', {
      name: 'Save',
    })
    expect(save).toBeDisabled()

    const name = screen.getByLabelText('Display name')
    await events.clear(name)
    expect(save).toBeDisabled()
    await events.type(name, ' New Name ')
    await events.click(save)

    await waitFor(() => {
      expect(changes(calls)).toEqual([{ display_name: 'New Name' }])
    })
    await waitFor(() => {
      expect(save).toBeDisabled()
    })
  })

  it('saves a free nickname and then waits 30 days', async () => {
    const { calls, events } = await openProfile()
    const field = screen.getByLabelText('Nickname')
    const save = within(formOf('Nickname')).getByRole('button', {
      name: 'Save',
    })
    expect(field).toHaveValue('demo_user')
    expect(save).toBeDisabled()

    await events.clear(field)
    await events.type(field, ' New_Nick ')
    expect(await screen.findByText('This nickname is free.')).toBeVisible()
    await events.click(save)

    await waitFor(() => {
      expect(changes(calls)).toEqual([{ username: 'new_nick' }])
    })
    expect(
      await screen.findByText(
        'You can change your nickname again on February 1, 2026.',
      ),
    ).toBeVisible()
    expect(screen.getByLabelText('Nickname')).toBeDisabled()
  })

  it('does not save a nickname that is taken or badly formed', async () => {
    const { calls, events } = await openProfile()
    const field = screen.getByLabelText('Nickname')
    const save = within(formOf('Nickname')).getByRole('button', {
      name: 'Save',
    })

    await events.clear(field)
    await events.type(field, 'no-dashes')
    expect(
      screen.getByText('3–30 Latin letters, digits or underscores.'),
    ).toBeVisible()
    expect(field).toHaveAttribute('aria-invalid', 'true')

    await events.clear(field)
    await events.type(field, TAKEN_USERNAME)
    expect(await screen.findByText('This nickname is taken.')).toBeVisible()
    expect(save).toBeDisabled()
    expect(changes(calls)).toEqual([])
  })

  it('shows when a recently changed nickname can change again', async () => {
    await openProfile(
      demoUser({ username_change_available_at: '2026-03-05T00:00:00Z' }),
    )

    expect(screen.getByLabelText('Nickname')).toBeDisabled()
    expect(
      screen.getByText('You can change your nickname again on March 5, 2026.'),
    ).toBeVisible()
  })

  it('chooses a default avatar at once', async () => {
    const { calls, events } = await openProfile()
    await events.click(screen.getByRole('button', { name: 'Avatar 5' }))
    await waitFor(() => {
      expect(changes(calls)).toEqual([{ default_avatar: 'avatar_05' }])
    })
    expect(
      await screen.findByRole('button', { name: 'Avatar 5', pressed: true }),
    ).toBeInTheDocument()
  })

  it('uploads and removes a picture', async () => {
    const { calls, events } = await openProfile(
      demoUser({ default_avatar: 'avatar_02' }),
    )
    expect(
      screen.queryByRole('button', { name: 'Remove picture' }),
    ).not.toBeInTheDocument()

    await events.upload(
      screen.getByTestId('avatar-file'),
      picture('me.png', 1000),
    )

    const remove = await screen.findByRole('button', { name: 'Remove picture' })
    expect(calls.some((call) => call.method === 'PUT')).toBe(true)
    // An uploaded picture is not one of the defaults.
    expect(
      screen.queryByRole('button', { pressed: true, name: /Avatar/ }),
    ).not.toBeInTheDocument()

    await events.click(remove)
    await waitFor(() => {
      expect(
        screen.queryByRole('button', { name: 'Remove picture' }),
      ).not.toBeInTheDocument()
    })
  })

  it('refuses a picture over the size limit before sending it', async () => {
    const { calls } = await openProfile()
    fireEvent.change(screen.getByTestId('avatar-file'), {
      target: { files: [picture('big.png', AVATAR_MAX_BYTES + 1)] },
    })
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('errors.file_too_large'),
    )
    expect(calls.some((call) => call.method === 'PUT')).toBe(false)
  })

  it('ignores an empty file choice', async () => {
    const { calls } = await openProfile()
    fireEvent.change(screen.getByTestId('avatar-file'), {
      target: { files: [] },
    })
    expect(calls.some((call) => call.method === 'PUT')).toBe(false)
  })

  it('switches the language and theme and saves them', async () => {
    const { calls, events } = await openProfile()
    await events.click(screen.getByRole('button', { name: 'Dark' }))
    expect(document.documentElement).toHaveClass('dark')
    await events.click(
      screen.getByRole('button', {
        name: resources.ru.translation.language.native,
      }),
    )
    expect(i18n.language).toBe('ru')
    await waitFor(() => {
      expect(changes(calls)).toEqual([{ theme: 'dark' }, { locale: 'ru' }])
    })
  })

  it('turns sections on and off in the list order', async () => {
    const { calls, events } = await openProfile(
      demoUser({ enabled_sections: ['workouts'] }),
    )
    await events.click(screen.getByRole('switch', { name: /Watchlist/ }))
    await waitFor(() => {
      expect(changes(calls)).toEqual([
        { enabled_sections: ['watchlist', 'workouts'] },
      ])
    })
    const [side] = screen.getAllByRole('navigation')
    await waitFor(() => {
      expect(
        within(side).getByRole('link', { name: 'Watchlist' }),
      ).toBeInTheDocument()
    })

    await events.click(screen.getByRole('switch', { name: /Workouts/ }))
    await waitFor(() => {
      expect(changes(calls)).toContainEqual({ enabled_sections: ['watchlist'] })
    })
  })

  it('shows an error when saving fails', async () => {
    const { events } = await openProfile()
    const original = globalThis.fetch
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>((input, init) =>
        init?.method === 'PATCH'
          ? Promise.reject(new TypeError('offline'))
          : original(input, init),
      ),
    )
    await events.click(screen.getByRole('switch', { name: /Watchlist/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('errors.network'),
    )
  })

  it('signs out to the welcome screen', async () => {
    const { events } = await openProfile()
    expect(
      screen.getByText('Signed in as demo@example.test'),
    ).toBeInTheDocument()
    await events.click(screen.getByRole('button', { name: 'Sign out' }))
    expect(
      await screen.findByRole('link', { name: 'Sign in with Google' }),
    ).toBeInTheDocument()
  })

  it('deletes the account only after the email is typed', async () => {
    const { calls, events } = await openProfile()
    await events.click(screen.getByRole('button', { name: 'Delete account' }))

    const confirm = screen.getByRole('button', { name: 'Delete account' })
    expect(confirm).toBeDisabled()
    await events.type(
      screen.getByLabelText('Type your email to confirm'),
      'other@example.test',
    )
    expect(confirm).toBeDisabled()
    await events.clear(screen.getByLabelText('Type your email to confirm'))
    await events.type(
      screen.getByLabelText('Type your email to confirm'),
      ' Demo@Example.test ',
    )
    await events.click(confirm)

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Your account will be deleted on February 1, 2026',
    )
    expect(changes(calls, 'POST')).toEqual([
      { confirm_email: 'Demo@Example.test' },
    ])
  })

  it('can cancel the deletion form', async () => {
    const { events } = await openProfile()
    await events.click(screen.getByRole('button', { name: 'Delete account' }))
    await events.type(
      screen.getByLabelText('Type your email to confirm'),
      'demo@example.test',
    )
    await events.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(
      screen.queryByLabelText('Type your email to confirm'),
    ).not.toBeInTheDocument()
    await events.click(screen.getByRole('button', { name: 'Delete account' }))
    expect(screen.getByLabelText('Type your email to confirm')).toHaveValue('')
  })
})
