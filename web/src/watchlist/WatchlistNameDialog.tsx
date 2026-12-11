import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import {
  useCreateWatchlist,
  useUpdateWatchlist,
  type WatchlistResponse,
} from '@/api/generated'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { errorMessage } from '@/i18n/errors'
import { useWatchlistCache } from './cache'
import { WATCHLIST_NAME_MAX_LENGTH } from './limits'

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** The watchlist to rename; without it the dialog creates a new one. */
  watchlist?: WatchlistResponse
}

/** Creates a watchlist (and opens it) or renames one. */
export function WatchlistNameDialog({ open, onOpenChange, watchlist }: Props) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent showCloseButton={false} aria-describedby={undefined}>
        {/* Mounted only while open, so the field starts fresh every time. */}
        {open ? (
          <NameForm watchlist={watchlist} onDone={() => onOpenChange(false)} />
        ) : null}
      </DialogContent>
    </Dialog>
  )
}

function NameForm({
  watchlist,
  onDone,
}: {
  watchlist?: WatchlistResponse
  onDone: () => void
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const cache = useWatchlistCache()
  const [name, setName] = useState(watchlist?.name ?? '')
  const create = useCreateWatchlist({
    mutation: {
      onSuccess: (created) => {
        cache.store(created)
        onDone()
        void navigate(`/watchlist/${created.id}`)
      },
    },
  })
  const rename = useUpdateWatchlist({
    mutation: {
      onSuccess: (renamed) => {
        cache.store(renamed)
        onDone()
      },
    },
  })
  const pending = create.isPending || rename.isPending
  const error = create.error ?? rename.error
  const trimmed = name.trim()

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!trimmed || pending) return
    if (watchlist) {
      rename.mutate({ watchlistId: watchlist.id, data: { name: trimmed } })
    } else {
      create.mutate({ data: { name: trimmed } })
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <DialogHeader>
        <DialogTitle>
          {watchlist ? t('watchlist.renameTitle') : t('watchlist.create')}
        </DialogTitle>
      </DialogHeader>
      <div className="space-y-2">
        <Label htmlFor="watchlist-name">{t('watchlist.nameLabel')}</Label>
        <Input
          id="watchlist-name"
          value={name}
          maxLength={WATCHLIST_NAME_MAX_LENGTH}
          autoComplete="off"
          autoFocus
          onChange={(event) => setName(event.target.value)}
        />
      </div>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(t, error)}
        </p>
      ) : null}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onDone}>
          {t('common.cancel')}
        </Button>
        <Button type="submit" disabled={!trimmed || pending}>
          {watchlist ? t('common.save') : t('watchlist.createButton')}
        </Button>
      </DialogFooter>
    </form>
  )
}
