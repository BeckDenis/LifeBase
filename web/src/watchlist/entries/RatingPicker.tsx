import { useTranslation } from 'react-i18next'
import { cn } from '@/lib/utils'
import { ratingClasses } from './colors'

/** Ten coloured buttons, 1 to 10; choosing the current rating again clears it. */
export function RatingPicker({
  value,
  onChange,
  label,
}: {
  value: number | null
  onChange: (rating: number | null) => void
  label: string
}) {
  const { t } = useTranslation()
  return (
    <div role="group" aria-label={label} className="grid grid-cols-10 gap-1">
      {Array.from({ length: 10 }, (_, index) => index + 1).map((rating) => {
        const chosen = value === rating
        return (
          <button
            key={rating}
            type="button"
            aria-pressed={chosen}
            aria-label={t('entries.sheet.rate', { rating })}
            onClick={() => onChange(chosen ? null : rating)}
            className={cn(
              'h-10 rounded-lg border-2 text-sm font-semibold tabular-nums transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
              chosen
                ? cn(ratingClasses(rating), 'border-transparent')
                : 'border-border hover:bg-muted',
            )}
          >
            {rating}
          </button>
        )
      })}
    </div>
  )
}
