import { createBrowserRouter, type RouteObject } from 'react-router'
import { AppLayout } from '@/layout/AppLayout'
import { HomePage } from '@/pages/HomePage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { PlaceholderPage } from '@/pages/PlaceholderPage'

export const routes: RouteObject[] = [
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
        element: <PlaceholderPage titleKey="nav.profile" />,
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

export function createRouter() {
  return createBrowserRouter(routes)
}
