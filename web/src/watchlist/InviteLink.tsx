import { Check, Copy, Download, Share2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { CreatedInviteResponse } from '@/api/generated'
import { formatLongDate } from '@/auth/session'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { qrPicture } from './qr'
import { QrCode } from './QrCode'

/** A new invite: the link to copy or share and its QR code to show or save. */
export function InviteLink({ invite }: { invite: CreatedInviteResponse }) {
  const { t, i18n } = useTranslation()
  const [copied, setCopied] = useState(false)
  const canShare = typeof navigator.share === 'function'

  const copy = async () => {
    await navigator.clipboard.writeText(invite.url)
    setCopied(true)
  }
  const share = () =>
    navigator.share({ title: t('invite.title'), url: invite.url }).catch(() => {
      // The person closed the share sheet: nothing to do.
    })
  const saveQr = async () => {
    const picture = await qrPicture(invite.url)
    const address = URL.createObjectURL(picture)
    const link = document.createElement('a')
    link.href = address
    link.download = 'lifebase-invite.png'
    link.click()
    URL.revokeObjectURL(address)
  }

  return (
    <div className="space-y-3">
      <label className="block space-y-1.5">
        <span className="text-sm font-medium">{t('watchlist.inviteLink')}</span>
        <Input
          readOnly
          value={invite.url}
          onFocus={(event) => event.target.select()}
        />
      </label>
      <p className="text-xs text-muted-foreground">
        {t('watchlist.linkExpires', {
          date: formatLongDate(i18n.language, invite.expires_at),
        })}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" onClick={() => void copy()}>
          {copied ? <Check /> : <Copy />}
          {copied ? t('watchlist.copied') : t('watchlist.copy')}
        </Button>
        {canShare ? (
          <Button variant="outline" size="sm" onClick={() => void share()}>
            <Share2 />
            {t('watchlist.share')}
          </Button>
        ) : null}
        <Button variant="outline" size="sm" onClick={() => void saveQr()}>
          <Download />
          {t('watchlist.saveQr')}
        </Button>
      </div>
      <QrCode
        text={invite.url}
        label={t('watchlist.qrLabel')}
        className="mx-auto size-56 rounded-lg"
      />
    </div>
  )
}
