import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const backend = process.env.BACKEND_URL || 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    // Workaround: inotify misses files replaced via rename on Docker bind mounts. See CLAUDE.md#pitfalls
    watch: { usePolling: true, interval: 300 },
    proxy: {
      '/api': backend,
      '/media': backend,
      '/uploads': backend,
      '/exports': backend,
    },
  },
});
