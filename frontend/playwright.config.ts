import { defineConfig } from '@playwright/test'

// Own ports and database, so a running `make dev` is left alone.
// E2E_HOSTED=1 runs the same tests against the public build: one process, one port, rooms per visitor.
const hosted = process.env.E2E_HOSTED === '1'
export default defineConfig({
  testDir: 'tests/e2e',
  timeout: 150_000,
  workers: 1,
  use: {
    baseURL: hosted ? 'http://localhost:8791' : 'http://localhost:5188',
    channel: 'chrome', // installed Google Chrome; no browser download
    screenshot: 'only-on-failure',
  },
  webServer: hosted ? [{
    command: 'cd ../backend && WINGDROP_HOSTED=1 uv run uvicorn app.main:app --host 127.0.0.1 --port 8791 --timeout-graceful-shutdown 1',
    url: 'http://127.0.0.1:8791/api/health',
    reuseExistingServer: false,
  }] : [
    {
      command: 'rm -f ../backend/e2e.db && cd ../backend && SWIGGY_MODE=fixture WINGDROP_FIXTURE_SET=sample WINGDROP_DB=$PWD/e2e.db uv run uvicorn app.main:app --host 127.0.0.1 --port 8765 --timeout-graceful-shutdown 1',
      url: 'http://127.0.0.1:8765/api/health',
      reuseExistingServer: false,
    },
    { command: 'BACKEND_PORT=8765 npx vite --port 5188 --strictPort', url: 'http://localhost:5188', reuseExistingServer: false },
  ],
})
