import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "e2e",
  use: {
    baseURL: `http://127.0.0.1:${process.env.RI_WEB_PORT || 3000}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  timeout: 45000,
});
