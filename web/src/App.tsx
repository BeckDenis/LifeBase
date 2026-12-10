import { useState } from 'react'
import { RouterProvider } from 'react-router'
import { LocaleSync } from '@/i18n/LocaleSync'
import { createRouter } from '@/router'
import { ThemeProvider } from '@/theme/ThemeProvider'

export default function App() {
  const [router] = useState(createRouter)
  return (
    <ThemeProvider>
      <LocaleSync />
      <RouterProvider router={router} />
    </ThemeProvider>
  )
}
