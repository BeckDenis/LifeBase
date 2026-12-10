import { useEffect, useState } from 'react'
import { useCheckUsernameAvailability } from '@/api/generated'
import { normalizeUsername, USERNAME_PATTERN } from '@/profile/limits'

/** How long typing must pause before the website asks whether a nickname is free. */
export const USERNAME_CHECK_DELAY_MS = 300

export type UsernameStatus =
  'current' | 'invalid' | 'checking' | 'available' | 'taken'

function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs)
    return () => clearTimeout(timer)
  }, [value, delayMs])
  return debounced
}

/** Whether a typed nickname can be taken: the format first, then the server. */
export function useUsernameStatus(
  value: string,
  current: string,
): UsernameStatus {
  const username = normalizeUsername(value)
  const valid = USERNAME_PATTERN.test(username)
  const settled =
    useDebouncedValue(username, USERNAME_CHECK_DELAY_MS) === username
  const check = valid && username !== current && settled
  const availability = useCheckUsernameAvailability(
    { username },
    { query: { enabled: check, staleTime: 30_000, retry: false } },
  )
  if (username === current) {
    return 'current'
  }
  if (!valid) {
    return 'invalid'
  }
  if (!check || !availability.data) {
    return 'checking'
  }
  return availability.data.available ? 'available' : 'taken'
}
