import { createBrowserRouter, type RouteObject } from 'react-router'
import { SessionGate } from '@/auth/SessionGate'
import { WelcomePage } from '@/auth/WelcomePage'
import { AppLayout } from '@/layout/AppLayout'
import { HomePage } from '@/pages/HomePage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { OnboardingRoute } from '@/pages/OnboardingPage'
import { PlaceholderPage } from '@/pages/PlaceholderPage'
import { PrivacyPage } from '@/pages/PrivacyPage'
import { ProfilePage } from '@/pages/ProfilePage'
import { InvitePage } from '@/watchlist/InvitePage'
import { WatchlistPage } from '@/watchlist/WatchlistPage'
import { WatchlistsPage } from '@/watchlist/WatchlistsPage'

export const routes: RouteObject[] = [
  // Open to everyone.
  { path: 'welcome', element: <WelcomePage /> },
  { path: 'privacy', element: <PrivacyPage /> },
  { path: 'onboarding', element: <OnboardingRoute /> },
  // An invite link: visitors sign in from here, so it is outside the gate.
  { path: 'invite/:token', element: <InvitePage /> },
  // The portal itself: signed-in users who finished onboarding.
  {
    element: <SessionGate />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <HomePage /> },
          { path: 'watchlist', element: <WatchlistsPage /> },
          { path: 'watchlist/:watchlistId', element: <WatchlistPage /> },
          {
            path: 'workouts',
            element: <PlaceholderPage titleKey="sections.workouts.title" />,
          },
          {
            path: 'profile',
            element: <ProfilePage />,
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]

export function createRouter() {
  return createBrowserRouter(routes)
}
