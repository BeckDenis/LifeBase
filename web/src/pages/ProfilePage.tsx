import { useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Section,
  useDeleteAvatar,
  useRequestAccountDeletion,
  useUploadAvatar,
  type Locale,
} from '@/api/generated'
import {
  formatLongDate,
  useCurrentUser,
  useLeavePortal,
  useSaveProfile,
  useSignOutAndLeave,
  useStoreProfile,
} from '@/auth/session'
import { ChoiceButton } from '@/components/ChoiceButton'
import { TmdbAttribution } from '@/components/TmdbAttribution'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { errorMessage } from '@/i18n/errors'
import { nativeLanguageName, SUPPORTED_LOCALES } from '@/i18n/locale'
import { DefaultAvatarPicker } from '@/profile/DefaultAvatarPicker'
import {
  AVATAR_MAX_BYTES,
  AVATAR_TYPES,
  DISPLAY_NAME_MAX_LENGTH,
  normalizeUsername,
} from '@/profile/limits'
import { UserAvatar } from '@/profile/UserAvatar'
import { UsernameField } from '@/profile/UsernameField'
import { useUsernameStatus } from '@/profile/usernameStatus'
import { THEME_MODES, type ThemeMode } from '@/theme/theme'
import { useTheme } from '@/theme/useTheme'

function Problem({ error }: { error: unknown }) {
  const { t } = useTranslation()
  return error ? (
    <p role="alert" className="text-sm text-destructive">
      {errorMessage(t, error)}
    </p>
  ) : null
}

function ProfileCard({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>{title}</h2>
        </CardTitle>
        {description ? <CardDescription>{description}</CardDescription> : null}
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  )
}

/** The nickname: changed with its own Save button, at most once in 30 days. */
function UsernameForm() {
  const { t, i18n } = useTranslation()
  const user = useCurrentUser()
  const save = useSaveProfile()
  const [username, setUsername] = useState(user.username)
  const status = useUsernameStatus(username, user.username)
  const lockedUntil = user.username_change_available_at
  const hint = lockedUntil
    ? t('username.changeAvailableAt', {
        date: formatLongDate(i18n.language, lockedUntil),
      })
    : t('username.changeLimit')

  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate({ data: { username: normalizeUsername(username) } })
      }}
    >
      <UsernameField
        id="username"
        value={username}
        status={status}
        onChange={setUsername}
        disabled={Boolean(lockedUntil)}
        hint={hint}
        action={
          <Button
            type="submit"
            disabled={save.isPending || status !== 'available'}
          >
            {t('common.save')}
          </Button>
        }
      />
      {status === 'available' ? (
        <p className="text-xs text-muted-foreground">{hint}</p>
      ) : null}
      <Problem error={save.error} />
    </form>
  )
}

/** Name, nickname and avatar: a default picture or an uploaded one. */
function IdentityCard() {
  const { t } = useTranslation()
  const user = useCurrentUser()
  const store = useStoreProfile()
  const save = useSaveProfile()
  const [name, setName] = useState(user.display_name)
  const [tooLarge, setTooLarge] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const upload = useUploadAvatar({ mutation: { onSuccess: store } })
  const remove = useDeleteAvatar({ mutation: { onSuccess: store } })
  const busy = save.isPending || upload.isPending || remove.isPending
  const trimmed = name.trim()

  const chooseFile = (file: File | undefined) => {
    if (fileInput.current) {
      // Choosing the same file again must fire the change event again.
      fileInput.current.value = ''
    }
    if (!file) {
      return
    }
    // Checked here too, so a big photo is refused before it is sent.
    setTooLarge(file.size > AVATAR_MAX_BYTES)
    if (file.size > AVATAR_MAX_BYTES) {
      return
    }
    upload.mutate({ data: { file } })
  }

  return (
    <ProfileCard title={t('profile.identityTitle')}>
      <form
        className="space-y-2"
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate({ data: { display_name: trimmed } })
        }}
      >
        <Label htmlFor="display-name">{t('profile.displayName')}</Label>
        <div className="flex gap-2">
          <Input
            id="display-name"
            value={name}
            maxLength={DISPLAY_NAME_MAX_LENGTH}
            onChange={(event) => setName(event.target.value)}
          />
          <Button
            type="submit"
            disabled={busy || !trimmed || trimmed === user.display_name}
          >
            {t('common.save')}
          </Button>
        </div>
      </form>

      <UsernameForm />

      <div className="space-y-3">
        <p className="text-sm font-medium">{t('profile.avatar')}</p>
        <div className="flex flex-wrap items-center gap-3">
          <UserAvatar user={user} className="size-16 text-2xl" />
          <input
            ref={fileInput}
            type="file"
            accept={AVATAR_TYPES}
            className="hidden"
            data-testid="avatar-file"
            onChange={(event) => chooseFile(event.target.files?.[0])}
          />
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => fileInput.current?.click()}
          >
            {t('profile.uploadAvatar')}
          </Button>
          {user.avatar_url ? (
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() => remove.mutate()}
            >
              {t('profile.removeAvatar')}
            </Button>
          ) : null}
        </div>
        <p className="text-xs text-muted-foreground">
          {t('profile.avatarHint')}
        </p>
        <DefaultAvatarPicker
          selected={user.avatar_url ? null : user.default_avatar}
          disabled={busy}
          onSelect={(code) => save.mutate({ data: { default_avatar: code } })}
        />
      </div>
      <Problem error={save.error ?? upload.error ?? remove.error} />
      {tooLarge ? (
        <p role="alert" className="text-sm text-destructive">
          {t('errors.file_too_large')}
        </p>
      ) : null}
    </ProfileCard>
  )
}

/** Language and theme apply at once and are saved to the profile. */
function AppearanceCard() {
  const { t, i18n } = useTranslation()
  const user = useCurrentUser()
  const save = useSaveProfile()
  const { setMode } = useTheme()

  const chooseLocale = (locale: Locale) => {
    void i18n.changeLanguage(locale)
    save.mutate({ data: { locale } })
  }
  const chooseTheme = (theme: ThemeMode) => {
    setMode(theme)
    save.mutate({ data: { theme } })
  }

  return (
    <ProfileCard title={t('profile.appearanceTitle')}>
      <div className="space-y-2">
        <p className="text-sm font-medium">{t('language.label')}</p>
        <div className="flex flex-wrap gap-2">
          {SUPPORTED_LOCALES.map((locale) => (
            <ChoiceButton
              key={locale}
              selected={user.locale === locale}
              onClick={() => chooseLocale(locale)}
            >
              {nativeLanguageName(t, locale)}
            </ChoiceButton>
          ))}
        </div>
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium">{t('theme.label')}</p>
        <div className="flex flex-wrap gap-2">
          {THEME_MODES.map((mode) => (
            <ChoiceButton
              key={mode}
              selected={user.theme === mode}
              onClick={() => chooseTheme(mode)}
            >
              {t(`theme.${mode}`)}
            </ChoiceButton>
          ))}
        </div>
      </div>
      <Problem error={save.error} />
    </ProfileCard>
  )
}

/** Which sections appear in the navigation and on the home page. */
function SectionsCard() {
  const { t } = useTranslation()
  const user = useCurrentUser()
  const save = useSaveProfile()

  const toggle = (section: Section, on: boolean) => {
    const others = user.enabled_sections.filter((item) => item !== section)
    // Keep the order of the section list, whatever order they were turned on in.
    const next = Object.values(Section).filter(
      (item) => others.includes(item) || (on && item === section),
    )
    save.mutate({ data: { enabled_sections: next } })
  }

  return (
    <ProfileCard
      title={t('profile.sectionsTitle')}
      description={t('profile.sectionsHint')}
    >
      {Object.values(Section).map((section) => (
        <div key={section} className="flex items-center justify-between gap-4">
          <Label
            htmlFor={`section-${section}`}
            className="flex flex-col items-start gap-1"
          >
            <span>{t(`sections.${section}.title`)}</span>
            <span className="font-normal text-muted-foreground">
              {t(`sections.${section}.summary`)}
            </span>
          </Label>
          <Switch
            id={`section-${section}`}
            checked={user.enabled_sections.includes(section)}
            disabled={save.isPending}
            onCheckedChange={(on) => toggle(section, on)}
          />
        </div>
      ))}
      <Problem error={save.error} />
    </ProfileCard>
  )
}

/** Sign out, and delete the account after typing its email. */
function AccountCard() {
  const { t } = useTranslation()
  const user = useCurrentUser()
  const leave = useLeavePortal()
  const signOut = useSignOutAndLeave()
  const [confirming, setConfirming] = useState(false)
  const [email, setEmail] = useState('')
  const deletion = useRequestAccountDeletion({
    mutation: {
      onSuccess: (result) =>
        leave({ deletionScheduledAt: result.deletion_scheduled_at }),
    },
  })
  const matches = email.trim().toLowerCase() === user.email.toLowerCase()

  return (
    <ProfileCard title={t('profile.accountTitle')}>
      <p className="text-sm text-muted-foreground">
        {t('profile.signedInAs', { email: user.email })}
      </p>
      <Button
        variant="outline"
        disabled={signOut.isPending}
        onClick={() => signOut.mutate({ data: null })}
      >
        {t('auth.signOut')}
      </Button>

      <div className="space-y-3 border-t pt-4">
        <h3 className="font-medium">{t('profile.deleteTitle')}</h3>
        <p className="text-sm text-muted-foreground">
          {t('profile.deleteText')}
        </p>
        {confirming ? (
          <form
            className="space-y-2"
            onSubmit={(event) => {
              event.preventDefault()
              deletion.mutate({ data: { confirm_email: email.trim() } })
            }}
          >
            <Label htmlFor="confirm-email">{t('profile.deleteConfirm')}</Label>
            <Input
              id="confirm-email"
              type="email"
              autoComplete="off"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                type="submit"
                variant="destructive"
                disabled={!matches || deletion.isPending}
              >
                {t('profile.deleteAccount')}
              </Button>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setConfirming(false)
                  setEmail('')
                }}
              >
                {t('common.cancel')}
              </Button>
            </div>
            <Problem error={deletion.error} />
          </form>
        ) : (
          <Button variant="destructive" onClick={() => setConfirming(true)}>
            {t('profile.deleteAccount')}
          </Button>
        )}
      </div>
    </ProfileCard>
  )
}

/** The user's own settings: everything saves at once, there is no Save-all button. */
export function ProfilePage() {
  const { t } = useTranslation()
  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold">{t('nav.profile')}</h1>
      <IdentityCard />
      <AppearanceCard />
      <SectionsCard />
      <AccountCard />
      <footer className="space-y-2 border-t pt-4">
        <h2 className="text-sm font-medium">{t('tmdb.title')}</h2>
        <TmdbAttribution />
      </footer>
    </div>
  )
}
