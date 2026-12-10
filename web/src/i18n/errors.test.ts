import { describe, expect, it } from 'vitest'
import { ApiError } from '../api/http'
import i18n, { resources } from '.'
import { errorMessage } from './errors'

describe('errorMessage', () => {
  it('translates the API error code', async () => {
    const error = new ApiError(403, 'registration_closed')
    expect(errorMessage(i18n.t, error)).toBe(
      'Registration is closed. Ask the administrator for access.',
    )
    await i18n.changeLanguage('ru')
    expect(errorMessage(i18n.t, error)).toBe(
      resources.ru.translation.errors.registration_closed,
    )
  })

  it('treats anything else as a connection problem', () => {
    expect(errorMessage(i18n.t, new TypeError('Failed to fetch'))).toBe(
      'No connection to the server. Check your internet connection.',
    )
  })
})
