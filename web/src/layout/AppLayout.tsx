import { useTranslation } from 'react-i18next'
import { NavLink, Outlet } from 'react-router'
import { useCurrentUser, useSaveProfile } from '@/auth/session'
import { cn } from '@/lib/utils'
import type { ThemeMode } from '@/theme/theme'
import { ThemeToggle } from '@/theme/ThemeToggle'
import { navItems, type NavItem } from './navigation'

function SideLink({ item }: { item: NavItem }) {
  const { t } = useTranslation()
  const Icon = item.icon
  return (
    <NavLink
      to={item.path}
      end={item.path === '/'}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
          isActive
            ? 'bg-accent text-accent-foreground'
            : 'text-muted-foreground hover:bg-accent/60 hover:text-foreground',
        )
      }
    >
      <Icon className="size-4" />
      {t(item.labelKey)}
    </NavLink>
  )
}

function TabLink({ item }: { item: NavItem }) {
  const { t } = useTranslation()
  const Icon = item.icon
  return (
    <NavLink
      to={item.path}
      end={item.path === '/'}
      className={({ isActive }) =>
        cn(
          'flex flex-1 flex-col items-center gap-1 py-2 text-xs font-medium transition-colors',
          isActive ? 'text-foreground' : 'text-muted-foreground',
        )
      }
    >
      <Icon className="size-5" />
      {t(item.labelKey)}
    </NavLink>
  )
}

/**
 * The frame around every page. Phones: a header and a bottom tab bar.
 * Desktop (md and wider): a side menu and a wide content area.
 */
export function AppLayout() {
  const { t } = useTranslation()
  const user = useCurrentUser()
  const save = useSaveProfile()
  const items = navItems(user.enabled_sections)
  const saveTheme = (theme: ThemeMode) => save.mutate({ data: { theme } })
  return (
    <div className="min-h-svh bg-background text-foreground md:flex">
      <aside className="sticky top-0 hidden h-svh w-60 shrink-0 flex-col border-r p-4 md:flex">
        <div className="mb-6 flex items-center justify-between px-3">
          <span className="text-lg font-semibold">LifeBase</span>
          <ThemeToggle onChange={saveTheme} />
        </div>
        <nav aria-label={t('nav.label')} className="flex flex-col gap-1">
          {items.map((item) => (
            <SideLink key={item.path} item={item} />
          ))}
        </nav>
      </aside>

      <header className="sticky top-0 z-10 flex items-center justify-between border-b bg-background/95 px-4 py-2 backdrop-blur md:hidden">
        <span className="text-lg font-semibold">LifeBase</span>
        <ThemeToggle onChange={saveTheme} />
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pt-6 pb-24 md:px-8 md:pb-8">
        <Outlet />
      </main>

      <nav
        aria-label={t('nav.label')}
        className="fixed inset-x-0 bottom-0 z-10 flex border-t bg-background/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden"
      >
        {items.map((item) => (
          <TabLink key={item.path} item={item} />
        ))}
      </nav>
    </div>
  )
}
