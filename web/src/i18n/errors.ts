import type { TFunction } from 'i18next'
import { ApiError } from '../api/http'

/** A message in the user's language for any error a request can end with. */
export function errorMessage(t: TFunction, error: unknown): string {
  if (error instanceof ApiError) {
    return t(`errors.${error.code}`)
  }
  return t('errors.network')
}
