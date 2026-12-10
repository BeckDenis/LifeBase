import type { DefaultAvatar, UserResponse } from '@/api/generated'

/** Temporary pictures until the author's illustrations replace them (same codes). */
export function defaultAvatarSrc(code: DefaultAvatar): string {
  return `/avatars/${code}.svg`
}

/** The picture to show: an uploaded one, else the chosen default, else none. */
export function avatarSrc(
  user: Pick<UserResponse, 'avatar_url' | 'default_avatar'>,
): string | null {
  if (user.avatar_url) {
    return user.avatar_url
  }
  return user.default_avatar ? defaultAvatarSrc(user.default_avatar) : null
}

export function initials(name: string): string {
  return name.trim().charAt(0).toUpperCase() || '?'
}
