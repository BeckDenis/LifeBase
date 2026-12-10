import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// The backend the development server forwards /api requests to.
// 127.0.0.1 rather than localhost: Node may resolve localhost to IPv6 (::1),
// while uvicorn listens on IPv4 by default.
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000'

// https://vite.dev/config/ and https://vitest.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    // "@/components/..." instead of long relative paths (also in tsconfig.app.json).
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    // Fixed port: PUBLIC_URL and the Google client's redirect URL point to it.
    port: 5173,
    strictPort: true,
    // The browser sees the website and the API on one origin (no CORS), so
    // cookies and the CSRF Origin check work as in production. The Host and
    // Origin headers are passed through unchanged.
    proxy: {
      '/api': { target: apiTarget },
    },
  },
  test: {
    // A simulated browser (DOM) for component tests.
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/main.tsx',
        'src/test/**',
        'src/**/*.test.{ts,tsx}',
        // Generated from the OpenAPI schema; our code that wraps it is tested.
        'src/api/generated.ts',
        // shadcn/ui components copied from the library; our pages using them are tested.
        'src/components/ui/**',
      ],
      reporter: ['text', 'html'],
      // CI fails when coverage drops below these values.
      thresholds: {
        lines: 90,
        statements: 90,
        functions: 90,
        branches: 85,
      },
    },
  },
})
