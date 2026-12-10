import { House, UserRound, type LucideIcon } from 'lucide-react'
import { enabledSections } from '@/sections'

export interface NavItem {
  path: string
  icon: LucideIcon
  labelKey:
    | 'nav.home'
    | 'nav.profile'
    | 'sections.watchlist.title'
    | 'sections.workouts.title'
}

/** Home, then the enabled sections, then the profile. */
export function navItems(enabledIds?: readonly string[]): NavItem[] {
  return [
    { path: '/', icon: House, labelKey: 'nav.home' },
    ...enabledSections(enabledIds).map((section) => ({
      path: section.path,
      icon: section.icon,
      labelKey: `sections.${section.id}.title` as const,
    })),
    { path: '/profile', icon: UserRound, labelKey: 'nav.profile' },
  ]
}
