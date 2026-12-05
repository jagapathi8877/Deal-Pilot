import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.ts",
  use: { baseURL: "http://127.0.0.1:3107" },
  webServer: {
    command: "pnpm start --port 3107",
    url: "http://127.0.0.1:3107",
    reuseExistingServer: true,
    timeout: 90000,
  },
});
