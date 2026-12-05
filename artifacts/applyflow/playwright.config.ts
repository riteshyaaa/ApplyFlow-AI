import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 12_000 },
  reporter: 'list',
  outputDir: '../../generated-artifacts/playwright-results',
  use: {
    baseURL: process.env.APPLYFLOW_BASE_URL ?? 'http://127.0.0.1:80',
    browserName: 'chromium',
    launchOptions: {
      executablePath: process.env.CHROMIUM_EXECUTABLE_PATH ?? '/repl/tools/bin/chromium',
      args: ['--no-sandbox', '--disable-dev-shm-usage'],
    },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
});
