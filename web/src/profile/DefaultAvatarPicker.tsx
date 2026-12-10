import { useTranslation } from 'react-i18next'
import { DefaultAvatar } from '@/api/generated'
import { cn } from '@/lib/utils'
import { defaultAvatarSrc } from './avatars'

/** The grid of default avatar pictures; `selected` is the chosen code, if any. */
export function DefaultAvatarPicker({
  selected,
  onSelect,
  disabled,
}: {
  selected: DefaultAvatar | null
  onSelect: (code: DefaultAvatar) => void
  disabled?: boolean
}) {
  const { t } = useTranslation()
  return (
    <div className="grid grid-cols-6 gap-2">
      {Object.values(DefaultAvatar).map((code, index) => (
        <button
          key={code}
          type="button"
          aria-pressed={selected === code}
          aria-label={t('profile.avatarOption', { number: index + 1 })}
          disabled={disabled}
          onClick={() => onSelect(code)}
          className={cn(
            'rounded-full p-0.5 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:opacity-50',
            selected === code && 'ring-2 ring-primary',
          )}
        >
          <img src={defaultAvatarSrc(code)} alt="" className="size-full" />
        </button>
      ))}
    </div>
  )
}
