import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const browsers = ["chromium", "firefox", "webkit"] as const;
const apiOnly = /contracts\.spec\.ts$/;
const firefoxHome = process.env.RI_FIREFOX_HOME;

// The bank evidence collector has a separate three-check Chromium contract.
// Only the isolated verification runner selects this three-engine matrix.
export default defineConfig(base, {
  forbidOnly: true,
  workers: process.env.CI ? 2 : 3,
  projects: [
    { name: "api", testMatch: apiOnly },
    ...browsers.map((browserName) => ({
      name: browserName,
      testIgnore: apiOnly,
      use: {
        browserName,
        launchOptions:
          browserName === "firefox" && firefoxHome
            ? { env: { ...process.env, CFFIXED_USER_HOME: firefoxHome } }
            : {},
      },
    })),
  ],
});
