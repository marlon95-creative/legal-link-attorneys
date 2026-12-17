import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the browser talks to Vite and Vite forwards /api to the Django server, so the session cookie
// stays same-origin and no CORS is needed. Change the target if Django runs elsewhere.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': { target: process.env.VITE_DEV_API || 'http://127.0.0.1:8000', changeOrigin: false } } },
});
