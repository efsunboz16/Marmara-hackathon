import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // shared/mock dosyaları repo kökünde; mock modunda Vite oradan sunar.
  server: { fs: { allow: ['..'] } },
  test: { environment: 'node', include: ['src/**/*.test.js'] },
})
