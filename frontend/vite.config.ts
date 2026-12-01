import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const api = process.env.POLARIS_DEV_BACKEND ?? 'http://127.0.0.1:8765';
const paths = ['/health', '/source-bundle', '/environment', '/icebergs', '/route', '/model', '/quality', '/hazard', '/forecast', '/scenarios', '/validation', '/observations'];
export default defineConfig({
  plugins: [react()],
  server: { proxy: Object.fromEntries(paths.map((path) => [path, api])) }
});
