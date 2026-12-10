import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate } from 'react-router'
import {
  Section,
  type Locale,
  type ProfileUpdate,
  type UserResponse,
} from '@/api/generated'
import { FullScreen } from '@/auth/FullScreen'
import { useCurrentUserQuery, useSaveProfile } from '@/auth/session'
import { ChoiceButton } from '@/components/ChoiceButton'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { errorMessage } from '@/i18n/errors'
import {
  isSupportedLocale,
  nativeLanguageName,
  SUPPORTED_LOCALES,
} from '@/i18n/locale'
import { DefaultAvatarPicker } from '@/profile/DefaultAvatarPicker'
import { DISPLAY_NAME_MAX_LENGTH, normalizeUsername } from '@/profile/limits'
import { UsernameField } from '@/profile/UsernameField'
import { useUsernameStatus } from '@/profile/usernameStatus'
import { THEME_MODES } from '@/theme/theme'
import { useTheme } from '@/theme/useTheme'

const STEPS = 3

/** Who may see onboarding: signed-in users who have not finished it yet. */
export function OnboardingRoute() {
  const { data: user, isPending } = useCurrentUserQuery()
  if (isPending) {
    return null
  }
  if (!user) {
    return <Navigate to="/welcome" replace />
  }
  if (user.onboarding_completed_at || user.deletion_scheduled_at) {
    return <Navigate to="/" replace />
  }
  return <OnboardingPage user={user} />
}

/**
 * The first-visit setup in three short steps: name and avatar, language and theme,
 * sections. Every step can be skipped; everything can be changed later in the profile.
 * Language and theme apply at once; the profile is saved when the user finishes.
 */
export function OnboardingPage({ user }: { user: UserResponse }) {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { mode, setMode } = useTheme()
  const [step, setStep] = useState(0)
  const [name, setName] = useState(user.display_name)
  const [username, setUsername] = useState(user.username)
  const usernameStatus = useUsernameStatus(username, user.username)
  const [avatar, setAvatar] = useState(user.default_avatar)
  const [sections, setSections] = useState<Section[]>(user.enabled_sections)
  const save = useSaveProfile()

  const finish = () => {
    const locale: Locale = isSupportedLocale(i18n.language)
      ? i18n.language
      : user.locale
    const changes: ProfileUpdate = {
      locale,
      theme: mode,
      enabled_sections: sections,
      onboarding_completed: true,
    }
    if (name.trim()) {
      changes.display_name = name.trim()
    }
    if (usernameStatus === 'available') {
      // Only a nickname known to be free, so skipping never fails on a typo.
      changes.username = normalizeUsername(username)
    }
    if (avatar && !user.avatar_url) {
      changes.default_avatar = avatar
    }
    save.mutate(
      { data: changes },
      { onSuccess: () => void navigate('/', { replace: true }) },
    )
  }

  const toggleSection = (section: Section, on: boolean) => {
    setSections((current) =>
      on ? [...current, section] : current.filter((item) => item !== section),
    )
  }

  return (
    <FullScreen>
      <div className="space-y-6">
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>
            {t('onboarding.step', { current: step + 1, total: STEPS })}
          </span>
          <Button
            variant="ghost"
            size="sm"
            disabled={save.isPending}
            onClick={finish}
          >
            {t('onboarding.skip')}
          </Button>
        </div>

        {step === 0 ? (
          <div className="space-y-5">
            <h1 className="text-2xl font-semibold">
              {t('onboarding.welcome')}
            </h1>
            <div className="space-y-2">
              <Label htmlFor="display-name">{t('profile.displayName')}</Label>
              <Input
                id="display-name"
                value={name}
                maxLength={DISPLAY_NAME_MAX_LENGTH}
                onChange={(event) => setName(event.target.value)}
              />
              <p className="text-xs text-muted-foreground">
                {t('onboarding.nameHint')}
              </p>
            </div>
            <UsernameField
              id="username"
              value={username}
              status={usernameStatus}
              onChange={setUsername}
              hint={t('username.onboardingHint')}
            />
            <div className="space-y-2">
              <p className="text-sm font-medium">{t('profile.avatar')}</p>
              <DefaultAvatarPicker selected={avatar} onSelect={setAvatar} />
              <p className="text-xs text-muted-foreground">
                {t('onboarding.avatarHint')}
              </p>
            </div>
          </div>
        ) : null}

        {step === 1 ? (
          <div className="space-y-5">
            <h1 className="text-2xl font-semibold">
              {t('onboarding.lookTitle')}
            </h1>
            <div className="space-y-2">
              <p className="text-sm font-medium">{t('language.label')}</p>
              <div className="flex flex-wrap gap-2">
                {SUPPORTED_LOCALES.map((locale) => (
                  <ChoiceButton
                    key={locale}
                    selected={i18n.language === locale}
                    onClick={() => void i18n.changeLanguage(locale)}
                  >
                    {nativeLanguageName(t, locale)}
                  </ChoiceButton>
                ))}
              </div>
            </div>
            <div className="space-y-2">
              <p className="text-sm font-medium">{t('theme.label')}</p>
              <div className="flex flex-wrap gap-2">
                {THEME_MODES.map((option) => (
                  <ChoiceButton
                    key={option}
                    selected={mode === option}
                    onClick={() => setMode(option)}
                  >
                    {t(`theme.${option}`)}
                  </ChoiceButton>
                ))}
              </div>
            </div>
          </div>
        ) : null}

        {step === 2 ? (
          <div className="space-y-5">
            <div className="space-y-1">
              <h1 className="text-2xl font-semibold">
                {t('onboarding.sectionsTitle')}
              </h1>
              <p className="text-sm text-muted-foreground">
                {t('onboarding.sectionsHint')}
              </p>
            </div>
            <div className="space-y-3">
              {Object.values(Section).map((section) => (
                <div
                  key={section}
                  className="flex items-start gap-3 rounded-lg border p-3"
                >
                  <Checkbox
                    id={`section-${section}`}
                    checked={sections.includes(section)}
                    onCheckedChange={(checked) =>
                      toggleSection(section, checked === true)
                    }
                  />
                  <Label
                    htmlFor={`section-${section}`}
                    className="flex flex-col items-start gap-1"
                  >
                    <span>{t(`sections.${section}.title`)}</span>
                    <span className="font-normal text-muted-foreground">
                      {t(`sections.${section}.summary`)}
                    </span>
                  </Label>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {save.error ? <p role="alert">{errorMessage(t, save.error)}</p> : null}

        <div className="flex justify-between gap-2">
          <Button
            variant="outline"
            disabled={step === 0}
            onClick={() => setStep(step - 1)}
          >
            {t('common.back')}
          </Button>
          {step < STEPS - 1 ? (
            <Button onClick={() => setStep(step + 1)}>
              {t('common.next')}
            </Button>
          ) : (
            <Button disabled={save.isPending} onClick={finish}>
              {t('onboarding.finish')}
            </Button>
          )}
        </div>
      </div>
    </FullScreen>
  )
}
