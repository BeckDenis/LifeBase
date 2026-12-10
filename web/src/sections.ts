import { Dumbbell, Film, type LucideIcon } from 'lucide-react'

/**
 * The portal's sections (mini-apps). Navigation and the home page are built from the
 * sections a user has enabled. Until the profile stores that choice (stage 4, step 7),
 * every section is enabled.
 */
export interface Section {
  id: 'watchlist' | 'workouts'
  path: string
  icon: LucideIcon
}

export const SECTIONS: readonly Section[] = [
  { id: 'watchlist', path: '/watchlist', icon: Film },
  { id: 'workouts', path: '/workouts', icon: Dumbbell },
]

export function enabledSections(enabledIds?: readonly string[]): Section[] {
  return enabledIds === undefined
    ? [...SECTIONS]
    : SECTIONS.filter((section) => enabledIds.includes(section.id))
}
