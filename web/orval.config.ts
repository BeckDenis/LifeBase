import { defineConfig } from 'orval'

// Generates the typed API client from the committed OpenAPI schema.
// Run `npm run api:generate` after the schema changes (scripts/export_openapi.py).
export default defineConfig({
  lifebase: {
    input: '../docs/api/openapi.json',
    output: {
      target: './src/api/generated.ts',
      mode: 'single',
      client: 'react-query',
      httpClient: 'fetch',
      // Every request goes through our function: cookies, errors, session refresh.
      override: {
        mutator: { path: './src/api/http.ts', name: 'http' },
        fetch: { includeHttpResponseReturnType: false },
      },
    },
  },
})
