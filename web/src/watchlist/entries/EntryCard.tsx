import { useTranslation } from 'react-i18next'
import type { MemberResponse, TitleResponse } from '@/api/generated'
import { cn } from '@/lib/utils'
import {
  genreClasses,
  LABEL_CLASSES,
  ratingClasses,
  STATUS_CLASSES,
} from './colors'

/** A small rounded tag: a status, a genre or a label. */
function Tag({ className, text }: { className: string; text: string }) {
  return (
    <span
      className={cn(
        'rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        className,
      )}
    >
      {text}
    </span>
  )
}

/** A rating on the 1-10 scale as a coloured square; a dashed one when there is none. */
export function Score({ rating }: { rating: number | null }) {
  const { t, i18n } = useTranslation()
  if (rating === null) {
    return (
      <span
        aria-label={t('entries.list.noRating')}
        className="flex size-8 items-center justify-center rounded-lg border-[1.5px] border-dashed text-sm text-muted-foreground"
      >
        –
      </span>
    )
  }
  const text = Number.isInteger(rating)
    ? String(rating)
    : rating.toLocaleString(i18n.language, { maximumFractionDigits: 1 })
  return (
    <span
      className={cn(
        'flex size-8 items-center justify-center rounded-lg text-sm font-semibold tabular-nums',
        ratingClasses(rating),
      )}
    >
      {text}
    </span>
  )
}

/**
 * The ratings at the card's right: each member's when `members` is given (small
 * watchlists), otherwise the user's own and the average.
 */
function Ratings({
  entry,
  members,
}: {
  entry: TitleResponse
  members?: MemberResponse[]
}) {
  const { t } = useTranslation()
  const rows = members
    ? members.map((member) => ({
        key: member.user_id,
        name: member.display_name,
        rating:
          entry.ratings.find((given) => given.user_id === member.user_id)
            ?.rating ?? null,
      }))
    : [
        {
          key: 'me',
          name: t('entries.list.myRating'),
          rating: entry.my_rating,
        },
        {
          key: 'average',
          name: t('entries.list.average'),
          rating: entry.average_rating,
        },
      ]
  return (
    <dl className="grid grid-cols-[auto_2rem] content-center items-center gap-x-2 gap-y-1.5 border-l-2 border-dashed p-3">
      {rows.map((row) => (
        <div key={row.key} className="contents">
          <dt className="max-w-20 truncate text-right text-xs text-muted-foreground">
            {row.name}
          </dt>
          <dd>
            <Score rating={row.rating} />
          </dd>
        </div>
      ))}
    </dl>
  )
}

export function EntryCard({
  entry,
  members,
  onOpen,
}: {
  entry: TitleResponse
  members?: MemberResponse[]
  /** Opens the entry; the whole card is the target, as in a list of tickets. */
  onOpen: () => void
}) {
  const { t, i18n } = useTranslation()
  const russian = i18n.language === 'ru'
  const meta = [
    t(`entries.kind.${entry.kind}`),
    entry.year === null ? null : String(entry.year),
    entry.season === null
      ? null
      : t('entries.list.progress', {
          season: entry.season,
          episode: entry.episode ?? 1,
        }),
  ].filter((part) => part !== null)
  const hasTags = entry.genres.length > 0 || entry.labels.length > 0

  return (
    <article
      tabIndex={0}
      aria-haspopup="dialog"
      onClick={onOpen}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          onOpen()
        }
      }}
      className="grid cursor-pointer grid-cols-[minmax(0,1fr)_auto] overflow-hidden rounded-xl border bg-card text-card-foreground transition-colors hover:bg-accent/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
    >
      <div className="min-w-0 space-y-2 p-3">
        <h3 className="leading-snug font-semibold break-words">
          {entry.title}
        </h3>
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm text-muted-foreground">
          <span>{meta.join(' · ')}</span>
          <Tag
            className={STATUS_CLASSES[entry.status]}
            text={t(`entries.status.${entry.status}`)}
          />
        </div>
        {hasTags ? (
          <div className="flex flex-wrap gap-1.5">
            {entry.genres.map((genre) => (
              <Tag
                key={genre.id}
                className={genreClasses(genre.tmdb_id)}
                text={russian ? genre.name_ru : genre.name_en}
              />
            ))}
            {entry.labels.map((label) => (
              <Tag
                key={label.id}
                className={cn(
                  LABEL_CLASSES[label.color],
                  'ring-1 ring-current/30 ring-inset',
                )}
                text={`# ${label.name}`}
              />
            ))}
          </div>
        ) : null}
      </div>
      <Ratings entry={entry} members={members} />
    </article>
  )
}
