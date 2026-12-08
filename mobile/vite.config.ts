import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The production build is written straight into the Python package so the
// desktop companion can serve it without needing Node on the laptop.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: '../desktop/airtrack/web',
    emptyOutDir: true,
    target: 'safari15',
    chunkSizeWarningLimit: 600,
  },
  server: {
    proxy: { '/ws': { target: 'ws://127.0.0.1:8765', ws: true } },
  },
  test: { environment: 'node', include: ['tests/**/*.test.ts'] },
});
