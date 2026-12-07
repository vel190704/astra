import { defineConfig } from "@playwright/test";

/** On-demand performance runs (not part of `make test`):
 *    ASTRA_PERF_URL=http://127.0.0.1:5174 pnpm exec playwright test -c perf/playwright.perf.config.ts
 * Needs a running web + API with the catalogue built. */
export default defineConfig({
  testDir: ".",
  testMatch: /.*\.perf\.ts$/,
  timeout: 120_000,
  reporter: "list",
  use: { viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 },
});
