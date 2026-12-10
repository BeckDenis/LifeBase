import type { UserResponse } from '@/api/generated'
import { cn } from '@/lib/utils'
import { avatarSrc, initials } from './avatars'

/** The user's picture, or the first letter of their name on a neutral circle. */
export function UserAvatar({
  user,
  className,
}: {
  user: Pick<UserResponse, 'avatar_url' | 'default_avatar' | 'display_name'>
  className?: string
}) {
  const src = avatarSrc(user)
  const classes = cn('size-10 shrink-0 rounded-full', className)
  if (src) {
    return <img src={src} alt="" className={cn(classes, 'object-cover')} />
  }
  return (
    <span
      aria-hidden="true"
      className={cn(
        classes,
        'flex items-center justify-center bg-muted font-medium text-muted-foreground',
      )}
    >
      {initials(user.display_name)}
    </span>
  )
}
