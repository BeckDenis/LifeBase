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

export const routes: RouteObject[] = [
  // Open to everyone.
  { path: 'welcome', element: <WelcomePage /> },
  { path: 'privacy', element: <PrivacyPage /> },
  { path: 'onboarding', element: <OnboardingRoute /> },
  // The portal itself: signed-in users who finished onboarding.
  {
    element: <SessionGate />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <HomePage /> },
          {
            path: 'watchlist',
            element: <PlaceholderPage titleKey="sections.watchlist.title" />,
          },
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
