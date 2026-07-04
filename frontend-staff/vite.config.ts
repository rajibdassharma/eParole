import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Staff portal dev server. Different port from applicant so both can
// run at once during dev.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
    },
  },
});
