import { defineConfig, devices } from "@playwright/test";

/** Smoke tests, one per page:  pnpm e2e   (or `make e2e` from the repo root)
 *
 * Playwright starts its own API on :8001 and web on :5174 (never the `make dev` pair on
 * :8000/:5173) with ASTRA_OFFLINE=1, so the weather card shows "no forecast" and nothing
 * leaves the machine.
 *
 * Database: its own, never the dev one. Before the API starts, backend/scripts/e2e_db.py drops
 * and recreates ASTRA_E2E_DATABASE_URL (default astra_e2e; the name must end in "_e2e"),
 * migrated and seeded with Chennai and the catalogue, and the API is pointed at it. Tests may
 * create and delete data freely. The first run builds a template (about 80 s); later runs
 * clone it in about a second. */
const API = "http://127.0.0.1:8001";
const E2E_DB =
  process.env.ASTRA_E2E_DATABASE_URL ?? "postgresql+psycopg://astra:astra@127.0.0.1:5433/astra_e2e";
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
      command:
        "uv run python scripts/e2e_db.py && " +
        "uv run uvicorn astra_api.main:create_app --factory --host 127.0.0.1 --port 8001",
      cwd: "../backend",
      url: `${API}/api/v1/health`,
      env: {
        ASTRA_E2E_DATABASE_URL: E2E_DB,
        ASTRA_DATABASE_URL: E2E_DB, // overrides .env: the e2e API never sees the dev database
        ASTRA_OFFLINE: "1",
        ASTRA_LOG_JSON: "0",
      },
      stdout: "pipe",
      reuseExistingServer: false,
      timeout: 300_000,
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
