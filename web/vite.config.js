import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: Object.fromEntries(['/api', '/mcp', '/logo.svg'].map(path => [
      path, { target: process.env.TWIGGY_WEB_API || 'http://127.0.0.1:8000', changeOrigin: true },
    ])),
  },
});
