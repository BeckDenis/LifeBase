import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, type RenderResult } from '@testing-library/react'
import type { ReactElement } from 'react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { routes } from '@/router'
import { ThemeProvider } from '@/theme/ThemeProvider'

function testQueryClient(): QueryClient {
  // No retries, so errors show at once.
  return new QueryClient({ defaultOptions: { queries: { retry: false } } })
}

/** Renders a component with a fresh query cache. */
export function renderWithProviders(ui: ReactElement): RenderResult {
  return render(
    <QueryClientProvider client={testQueryClient()}>{ui}</QueryClientProvider>,
  )
}

/** Renders the whole app at an address, as a browser would. */
export function renderRoute(path: string): RenderResult {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  return render(
    <QueryClientProvider client={testQueryClient()}>
      <ThemeProvider>
        <RouterProvider router={router} />
      </ThemeProvider>
    </QueryClientProvider>,
  )
}
