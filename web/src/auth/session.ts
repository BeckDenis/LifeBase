import { useQueryClient } from '@tanstack/react-query'
import {
  getGetCurrentUserQueryKey,
  useGetCurrentUser,
  useUpdateCurrentUser,
  type UserResponse,
} from '@/api/generated'
import { ApiError } from '@/api/http'

/** Address that starts Google sign-in: a full page navigation, not an API call. */
/** Query parameter the backend adds when Google sign-in fails (the error code). */
export const SIGN_IN_ERROR_PARAM = 'sign_in_error'

export const GOOGLE_SIGN_IN_URL = '/api/v1/auth/google/start'

/** The signed-in user's profile; fails with 401 for visitors. */
export function useCurrentUserQuery() {
  return useGetCurrentUser({ query: { retry: false, staleTime: 60_000 } })
}

/** The profile inside pages that SessionGate lets through. */
export function useCurrentUser(): UserResponse {
  const { data } = useCurrentUserQuery()
  if (!data) {
    throw new Error('useCurrentUser must be used inside SessionGate')
  }
  return data
}

export function isNotSignedIn(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401
}

/** Keeps every page in step after the profile changes. */
export function useStoreProfile(): (user: UserResponse) => void {
  const queryClient = useQueryClient()
  return (user) => {
    queryClient.setQueryData(getGetCurrentUserQueryKey(), user)
  }
}

/** Saves profile changes and updates the cached profile. */
export function useSaveProfile() {
  const store = useStoreProfile()
  return useUpdateCurrentUser({ mutation: { onSuccess: store } })
}
