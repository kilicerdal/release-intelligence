import { expect, type Locator, type Page, type Route } from "@playwright/test";

// Hold only the initial scripts. The server-rendered form must be safe even
// on a connection where the HTML arrives well before the event handlers.
export async function checkInitialControl(
  page: Page,
  path: string,
  control: Locator,
) {
  let release!: () => void;
  const scripts = new Promise<void>((resolve) => {
    release = resolve;
  });
  const hold = async (route: Route) => {
    if (route.request().resourceType() === "script") await scripts;
    await route.continue();
  };
  await page.route(/\.js(\?|$)/, hold);
  try {
    await page.goto(path, { waitUntil: "commit" });
    await expect(control).toBeVisible();
    await expect(control).toBeDisabled();
  } finally {
    release();
  }
  await expect(control).toBeEnabled();
  await page.waitForLoadState("load");
  await page.unroute(/\.js(\?|$)/, hold);
}
