import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Dev server is bound to localhost only (ADR-010); /api is proxied to the native uvicorn.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: Number(process.env.ASTRA_WEB_PORT ?? 5173),
    strictPort: true,
    // ASTRA_API_URL lets a second dev server (e.g. port 5174) use another API (8001).
    proxy: { "/api": process.env.ASTRA_API_URL ?? "http://127.0.0.1:8000" },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
