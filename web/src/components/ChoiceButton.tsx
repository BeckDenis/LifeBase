import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

/** One option of a small set (language, theme): a button that shows whether it is chosen. */
export function ChoiceButton({
  selected,
  onClick,
  disabled,
  children,
}: {
  selected: boolean
  onClick: () => void
  disabled?: boolean
  children: ReactNode
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        'rounded-lg border px-3 py-2 text-sm transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:opacity-50',
        selected
          ? 'border-primary bg-accent text-accent-foreground'
          : 'hover:bg-accent/50',
      )}
    >
      {children}
    </button>
  )
}
