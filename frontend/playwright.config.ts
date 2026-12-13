import { defineConfig, devices } from "@playwright/test";

/** Smoke tests, one per page:  pnpm e2e   (or `make e2e` from the repo root)
 *
 * Playwright starts its own API on :8001 and web on :5174 (never the `make dev` pair on
 * :8000/:5173) with ASTRA_OFFLINE=1, so the weather card shows "no forecast" and nothing
 * leaves the machine. The database is ASTRA_DATABASE_URL (from .env locally, the CI service
 * database in CI) and needs the migrations and `make catalogue`. */
const API = "http://127.0.0.1:8001";
const WEB = "http://127.0.0.1:5174";

export default defineConfig({
  testDir: "e2e",
  testMatch: /.*\.e2e\.ts$/,
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: WEB, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: "uv run uvicorn astra_api.main:create_app --factory --host 127.0.0.1 --port 8001",
      cwd: "../backend",
      url: `${API}/api/v1/health`,
      env: { ASTRA_OFFLINE: "1", ASTRA_LOG_JSON: "0" },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "pnpm exec vite --port 5174 --strictPort",
      url: WEB,
      env: { ASTRA_WEB_PORT: "5174", ASTRA_API_URL: API },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
