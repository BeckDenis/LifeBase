import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { enabledSections } from '@/sections'

/** The summary: one card per enabled section (placeholders until sections exist). */
export function HomePage() {
  const { t } = useTranslation()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">{t('home.title')}</h1>
        <p className="text-muted-foreground">{t('app.tagline')}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {enabledSections().map((section) => {
          const Icon = section.icon
          return (
            <Link
              key={section.id}
              to={section.path}
              className="rounded-xl focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              <Card className="h-full transition-colors hover:bg-accent/40">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Icon className="size-5" />
                    {t(`sections.${section.id}.title`)}
                  </CardTitle>
                  <CardDescription>
                    {t(`sections.${section.id}.summary`)}
                  </CardDescription>
                </CardHeader>
              </Card>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
