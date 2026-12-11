/**
 * TMDB serves posters in fixed widths: w92 for small thumbnails, w342 for the entry
 * sheet (sharp on phones at 2x). Loaded by the browser, allowed by the CSP.
 */
export function posterUrl(path: string, size: 'w92' | 'w342'): string {
  return `https://image.tmdb.org/t/p/${size}${path}`
}
