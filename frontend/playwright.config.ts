import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests', timeout: 45_000, workers: 1,
  use: {
    baseURL: process.env.POLARIS_URL ?? 'http://127.0.0.1:8765',
    serviceWorkers: 'block',
    launchOptions: process.env.POLARIS_CHROMIUM
      ? { executablePath: process.env.POLARIS_CHROMIUM, args: ['--no-sandbox'] } : {},
  },
});
