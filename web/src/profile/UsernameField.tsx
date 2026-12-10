import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'
import { USERNAME_MAX_LENGTH } from '@/profile/limits'
import type { UsernameStatus } from '@/profile/usernameStatus'

/**
 * The nickname input with "@" in front and a line saying whether the nickname is
 * free. `action` (a Save button) sits next to the input.
 */
export function UsernameField({
  id,
  value,
  status,
  onChange,
  disabled,
  action,
  hint,
}: {
  id: string
  value: string
  status: UsernameStatus
  onChange: (value: string) => void
  disabled?: boolean
  action?: ReactNode
  hint?: string
}) {
  const { t } = useTranslation()
  const messages: Record<UsernameStatus, string> = {
    current: hint ?? t('username.rules'),
    invalid: t('username.rules'),
    checking: t('username.checking'),
    available: t('username.available'),
    taken: t('username.taken'),
  }
  const problem = status === 'taken' || (status === 'invalid' && value !== '')
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{t('username.label')}</Label>
      <div className="flex gap-2">
        <div className="relative flex-1">
          <span
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted-foreground"
          >
            @
          </span>
          <Input
            id={id}
            className="pl-7"
            value={value}
            maxLength={USERNAME_MAX_LENGTH}
            autoCapitalize="none"
            autoComplete="off"
            spellCheck={false}
            disabled={disabled}
            aria-invalid={problem}
            aria-describedby={`${id}-status`}
            onChange={(event) => onChange(event.target.value)}
          />
        </div>
        {action}
      </div>
      <p
        id={`${id}-status`}
        aria-live="polite"
        className={cn(
          'text-xs',
          problem ? 'text-destructive' : 'text-muted-foreground',
        )}
      >
        {messages[status]}
      </p>
    </div>
  )
}
