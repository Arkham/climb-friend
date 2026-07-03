import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  timeout: 60000,
  webServer: {
    command: "pnpm build && pnpm preview",
    url: "http://localhost:4174",
    reuseExistingServer: false,
    timeout: 120000,
  },
  use: { baseURL: "http://localhost:4174", headless: true },
});
