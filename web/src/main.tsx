import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { createQueryClient } from './api/queryClient'
import { initI18n } from './i18n'

const root = document.getElementById('root')
if (!root) {
  throw new Error('Element #root is missing in index.html')
}

const queryClient = createQueryClient()

// Translations are bundled with the app, so this resolves at once.
void initI18n().then(() => {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </StrictMode>,
  )
})
