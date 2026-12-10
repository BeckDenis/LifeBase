import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { ThemeProvider } from './ThemeProvider'
import { ThemeToggle } from './ThemeToggle'
import { THEME_STORAGE_KEY } from './theme'
import { useTheme } from './useTheme'

describe('ThemeToggle', () => {
  it('switches to the chosen theme and remembers it', async () => {
    const user = userEvent.setup()
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    )
    expect(document.documentElement).not.toHaveClass('dark')

    await user.click(screen.getByRole('button', { name: 'Theme' }))
    await user.click(await screen.findByRole('menuitemradio', { name: 'Dark' }))

    expect(document.documentElement).toHaveClass('dark')
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')

    await user.click(screen.getByRole('button', { name: 'Theme' }))
    await user.click(
      await screen.findByRole('menuitemradio', { name: 'Light' }),
    )
    expect(document.documentElement).not.toHaveClass('dark')
  })

  it('starts with the remembered theme', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'dark')
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    )
    expect(document.documentElement).toHaveClass('dark')
  })
})

describe('useTheme', () => {
  it('needs the provider', () => {
    function Orphan() {
      useTheme()
      return null
    }
    expect(() => render(<Orphan />)).toThrow(/ThemeProvider/)
  })
})
