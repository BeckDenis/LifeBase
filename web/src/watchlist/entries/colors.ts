import type { LabelColor, TitleStatus } from '@/api/generated'

/*
 * Colours of statuses, genres, labels and ratings. Each is a pair of Tailwind classes
 * for the light theme with `dark:` counterparts, written out in full so Tailwind finds
 * them. A later design pass may move them into theme variables.
 */

export const STATUS_CLASSES: Record<TitleStatus, string> = {
  want: 'bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-200',
  now: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200',
  pause: 'bg-muted text-muted-foreground ring-1 ring-border ring-inset',
  done: 'bg-green-100 text-green-900 dark:bg-green-950 dark:text-green-200',
}

const HUES = {
  red: 'bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200',
  orange:
    'bg-orange-100 text-orange-900 dark:bg-orange-950 dark:text-orange-200',
  amber: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200',
  yellow:
    'bg-yellow-100 text-yellow-900 dark:bg-yellow-950 dark:text-yellow-200',
  lime: 'bg-lime-100 text-lime-900 dark:bg-lime-950 dark:text-lime-200',
  green: 'bg-green-100 text-green-900 dark:bg-green-950 dark:text-green-200',
  teal: 'bg-teal-100 text-teal-900 dark:bg-teal-950 dark:text-teal-200',
  cyan: 'bg-cyan-100 text-cyan-900 dark:bg-cyan-950 dark:text-cyan-200',
  sky: 'bg-sky-100 text-sky-900 dark:bg-sky-950 dark:text-sky-200',
  blue: 'bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-200',
  indigo:
    'bg-indigo-100 text-indigo-900 dark:bg-indigo-950 dark:text-indigo-200',
  violet:
    'bg-violet-100 text-violet-900 dark:bg-violet-950 dark:text-violet-200',
  purple:
    'bg-purple-100 text-purple-900 dark:bg-purple-950 dark:text-purple-200',
  pink: 'bg-pink-100 text-pink-900 dark:bg-pink-950 dark:text-pink-200',
  rose: 'bg-rose-100 text-rose-900 dark:bg-rose-950 dark:text-rose-200',
  stone: 'bg-stone-200 text-stone-900 dark:bg-stone-800 dark:text-stone-200',
  slate: 'bg-slate-200 text-slate-900 dark:bg-slate-800 dark:text-slate-200',
} as const

/** A colour per TMDB genre, so a genre looks the same everywhere. */
const GENRE_HUES: Record<number, keyof typeof HUES> = {
  28: 'red', // Action
  12: 'orange', // Adventure
  16: 'cyan', // Animation
  35: 'yellow', // Comedy
  80: 'slate', // Crime
  99: 'stone', // Documentary
  18: 'indigo', // Drama
  10751: 'lime', // Family
  14: 'purple', // Fantasy
  36: 'amber', // History
  27: 'violet', // Horror
  10402: 'pink', // Music
  9648: 'blue', // Mystery
  10749: 'rose', // Romance
  878: 'teal', // Science Fiction
  10770: 'stone', // TV Movie
  53: 'slate', // Thriller
  10752: 'green', // War
  37: 'amber', // Western
  10759: 'red', // Action & Adventure
  10762: 'lime', // Kids
  10763: 'stone', // News
  10764: 'sky', // Reality
  10765: 'teal', // Sci-Fi & Fantasy
  10766: 'rose', // Soap
  10767: 'sky', // Talk
  10768: 'green', // War & Politics
}

export function genreClasses(tmdbId: number): string {
  return HUES[GENRE_HUES[tmdbId] ?? 'slate']
}

export const LABEL_CLASSES: Record<LabelColor, string> = {
  gray: HUES.slate,
  red: HUES.red,
  orange: HUES.orange,
  yellow: HUES.yellow,
  green: HUES.green,
  teal: HUES.teal,
  blue: HUES.blue,
  purple: HUES.purple,
  pink: HUES.pink,
}

/** Ratings 1-10 from red to green, readable in both themes. */
const RATING_CLASSES = [
  'bg-red-600 text-white',
  'bg-orange-600 text-white',
  'bg-orange-500 text-black',
  'bg-amber-400 text-black',
  'bg-yellow-300 text-black',
  'bg-lime-300 text-black',
  'bg-lime-400 text-black',
  'bg-green-400 text-black',
  'bg-green-600 text-white',
  'bg-green-700 text-white',
]

export function ratingClasses(rating: number): string {
  const index = Math.min(Math.max(Math.round(rating), 1), 10) - 1
  return RATING_CLASSES[index]
}
