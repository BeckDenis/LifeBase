import { describe, expect, it } from 'vitest'
import { enabledSections, SECTIONS } from '@/sections'
import { navItems } from './navigation'

describe('navigation', () => {
  it('shows home, every section and the profile by default', () => {
    expect(navItems().map((item) => item.path)).toEqual([
      '/',
      '/watchlist',
      '/workouts',
      '/profile',
    ])
  })

  it('shows only the sections the user enabled', () => {
    expect(navItems(['workouts']).map((item) => item.path)).toEqual([
      '/',
      '/workouts',
      '/profile',
    ])
    expect(enabledSections([])).toEqual([])
    expect(enabledSections()).toEqual(SECTIONS)
  })
})
