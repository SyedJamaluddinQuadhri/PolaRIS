import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const api = 'http://127.0.0.1:8000';
const paths = ['/health', '/source-bundle', '/environment', '/icebergs', '/route', '/model', '/quality', '/hazard', '/forecast', '/scenarios'];
export default defineConfig({
  plugins: [react()],
  server: { proxy: Object.fromEntries(paths.map((path) => [path, api])) }
});
