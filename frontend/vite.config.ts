import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Where the FastAPI dev server is. Override with the W40K_API_URL environment
// variable, e.g. to run a second copy of the app on other ports.
const apiUrl = process.env.W40K_API_URL ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Forward /api calls to the FastAPI dev server, so the browser sees one
    // origin and we don't need CORS during development.
    proxy: {
      '/api': apiUrl,
    },
  },
})
