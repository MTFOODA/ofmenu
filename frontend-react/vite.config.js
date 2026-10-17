import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The Flask backend serves the API on port 5000. In dev, Vite proxies
// /api and /uploads to it so every request stays SAME-ORIGIN and the
// session cookie is always sent.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:5000', changeOrigin: false },
      '/uploads': { target: 'http://localhost:5000', changeOrigin: false }
    }
  },
  build: {
    outDir: 'dist',
    sourcemap: false
  }
});
