import { describe, expect, it } from 'vitest'
import { ApiError } from './http'
import { createQueryClient, shouldRetry } from './queryClient'

describe('shouldRetry', () => {
  it('does not retry client errors', () => {
    expect(shouldRetry(0, new ApiError(401, 'not_authenticated'))).toBe(false)
    expect(shouldRetry(0, new ApiError(422, 'validation_error'))).toBe(false)
  })

  it('retries server errors and network failures a limited number of times', () => {
    expect(shouldRetry(0, new ApiError(503, 'http_error'))).toBe(true)
    expect(shouldRetry(1, new TypeError('Failed to fetch'))).toBe(true)
    expect(shouldRetry(2, new TypeError('Failed to fetch'))).toBe(false)
  })
})

describe('createQueryClient', () => {
  it('uses the retry rule for queries and never retries changes', () => {
    const options = createQueryClient().getDefaultOptions()
    expect(options.queries?.retry).toBe(shouldRetry)
    expect(options.mutations?.retry).toBe(false)
  })
})
