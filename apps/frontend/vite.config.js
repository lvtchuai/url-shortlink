import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Khi chạy `npm run dev` ở local, proxy /api -> backend để khỏi vướng CORS.
// Khi chạy trong Docker, Nginx đảm nhiệm việc proxy này (xem nginx.conf).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
