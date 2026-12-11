import { Pencil, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import {
  LabelColor,
  useCreateWatchlistLabel,
  useDeleteLabel,
  useListWatchlistLabels,
  useUpdateLabel,
  type LabelResponse,
} from '@/api/generated'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/i18n/errors'
import { cn } from '@/lib/utils'
import { useRefreshEntries } from './cache'
import { ConfirmDialog } from './ConfirmDialog'
import { LABEL_CLASSES } from './entries/colors'
import { LABEL_NAME_MAX_LENGTH } from './limits'

interface Props {
  watchlistId: string
  open: boolean
  onOpenChange: (open: boolean) => void
}

/** The watchlist's own labels: any member creates, renames, recolours and deletes them. */
export function LabelsDialog({ watchlistId, open, onOpenChange }: Props) {
  const { t } = useTranslation()
  const labels = useListWatchlistLabels(
    watchlistId,
    { limit: 100 },
    { query: { enabled: open } },
  )
  const refresh = useRefreshEntries()
  const [editing, setEditing] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<LabelResponse | null>(null)
  const create = useCreateWatchlistLabel({ mutation: { onSuccess: refresh } })
  const update = useUpdateLabel({
    mutation: {
      onSuccess: async () => {
        await refresh()
        setEditing(null)
      },
    },
  })
  const remove = useDeleteLabel({
    mutation: {
      onSuccess: async () => {
        await refresh()
        setDeleting(null)
      },
    },
  })

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          setEditing(null)
          create.reset()
        }
        onOpenChange(next)
      }}
    >
      <DialogContent className="max-h-[92svh] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t('entries.labels.title')}</DialogTitle>
          <DialogDescription>{t('entries.labels.text')}</DialogDescription>
        </DialogHeader>

        {labels.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(t, labels.error)}
          </p>
        ) : labels.isPending ? (
          <p className="text-sm text-muted-foreground">{t('common.loading')}</p>
        ) : labels.data.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t('entries.labels.empty')}
          </p>
        ) : (
          <ul className="space-y-2">
            {labels.data.items.map((label) =>
              editing === label.id ? (
                <li key={label.id} className="rounded-lg border p-3">
                  <LabelEditor
                    initial={label}
                    submitText={t('entries.labels.save')}
                    pending={update.isPending}
                    error={update.error}
                    onCancel={() => {
                      setEditing(null)
                      update.reset()
                    }}
                    onSubmit={(name, color) =>
                      update.mutate({
                        labelId: label.id,
                        data: {
                          ...(name !== label.name ? { name } : {}),
                          ...(color !== label.color ? { color } : {}),
                        },
                      })
                    }
                  />
                </li>
              ) : (
                <li key={label.id} className="flex items-center gap-2">
                  <span
                    className={cn(
                      'min-w-0 truncate rounded-full px-3 py-1 text-sm font-medium',
                      LABEL_CLASSES[label.color],
                    )}
                  >
                    # {label.name}
                  </span>
                  <span className="flex-1" />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={t('entries.labels.edit', { name: label.name })}
                    onClick={() => {
                      update.reset()
                      setEditing(label.id)
                    }}
                  >
                    <Pencil className="size-4" />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={t('entries.labels.delete', {
                      name: label.name,
                    })}
                    onClick={() => {
                      remove.reset()
                      setDeleting(label)
                    }}
                  >
                    <Trash2 className="size-4" />
                  </Button>
                </li>
              ),
            )}
          </ul>
        )}

        <div className="space-y-3 border-t pt-4">
          <p className="text-sm font-medium">{t('entries.labels.new')}</p>
          <LabelEditor
            key={create.data?.id ?? 'new'}
            submitText={t('entries.labels.add')}
            pending={create.isPending}
            error={create.error}
            onSubmit={(name, color) =>
              create.mutate({ watchlistId, data: { name, color } })
            }
          />
        </div>

        <ConfirmDialog
          open={deleting !== null}
          onOpenChange={(next) => {
            if (!next) setDeleting(null)
          }}
          title={t('entries.labels.deleteTitle', {
            name: deleting?.name ?? '',
          })}
          text={t('entries.labels.deleteText')}
          confirm={t('entries.labels.deleteConfirm')}
          pending={remove.isPending}
          error={remove.error}
          onConfirm={() => {
            if (deleting) remove.mutate({ labelId: deleting.id })
          }}
        />
      </DialogContent>
    </Dialog>
  )
}

function LabelEditor({
  initial,
  submitText,
  pending,
  error,
  onSubmit,
  onCancel,
}: {
  initial?: LabelResponse
  submitText: string
  pending: boolean
  error: unknown
  onSubmit: (name: string, color: LabelColor) => void
  onCancel?: () => void
}) {
  const { t } = useTranslation()
  const [name, setName] = useState(initial?.name ?? '')
  const [color, setColor] = useState<LabelColor>(initial?.color ?? 'gray')
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (name.trim()) onSubmit(name.trim(), color)
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <Input
        value={name}
        maxLength={LABEL_NAME_MAX_LENGTH}
        aria-label={t('entries.labels.name')}
        placeholder={t('entries.labels.name')}
        autoFocus={initial !== undefined}
        onChange={(event) => setName(event.target.value)}
      />
      <div
        role="radiogroup"
        aria-label={t('entries.labels.color')}
        className="flex flex-wrap gap-1.5"
      >
        {Object.values(LabelColor).map((value) => (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={color === value}
            aria-label={t(`entries.labels.colors.${value}`)}
            onClick={() => setColor(value)}
            className={cn(
              'size-8 rounded-full border-2 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
              LABEL_CLASSES[value],
              color === value ? 'border-foreground' : 'border-transparent',
            )}
          />
        ))}
      </div>
      {error ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(t, error)}
        </p>
      ) : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={pending || !name.trim()}>
          {submitText}
        </Button>
        {onCancel ? (
          <Button type="button" variant="ghost" onClick={onCancel}>
            {t('entries.labels.cancel')}
          </Button>
        ) : null}
      </div>
    </form>
  )
}
