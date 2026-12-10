import { render, screen } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { createQueryClient } from './api/queryClient'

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
  it('renders the layout and the home page at the current address', () => {
    render(
      <QueryClientProvider client={createQueryClient()}>
        <App />
      </QueryClientProvider>,
    )
    expect(screen.getAllByText('LifeBase').length).toBeGreaterThan(0)
    expect(screen.getByRole('heading', { name: 'Today' })).toBeInTheDocument()
  })
})
