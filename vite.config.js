import { defineConfig } from 'vite'
export default defineConfig({
  base: './',
  server: {
    watch: { usePolling: true, interval: 440, ignored: ['**/work/**', '**/outputs/**', '**/public/data/**'] }
  },
  build: { chunkSizeWarningLimit: 900 }
})
