import { expect, test } from "@playwright/test";

test("Evidence integrity explains rejected reports and preserves local intake", async ({
  page,
}) => {
  await page.goto("/intake");
  await page.getByRole("button", { name: /Your JUnit XML/ }).click();
  await page.getByLabel("JUnit report").setInputFiles({
    name: "ambiguous.xml",
    mimeType: "application/xml",
    buffer: Buffer.from(
      '<testsuite tests="1" Failures="1"><testcase classname="Cart" name="total"/></testsuite>',
    ),
  });
  await page.getByRole("button", { name: "Continue to mapping" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Ambiguous JUnit counter name",
  );
  await page.getByRole("link", { name: "Explore evidence checks" }).click();
  await expect(
    page.getByRole("heading", { name: "Ambiguous JUnit counter name" }),
  ).toBeVisible();
  await expect(page.getByText("6 rejected", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /Checksum mismatch/ }).click();
  await expect(
    page.getByRole("heading", { name: "PNG checksum mismatch" }),
  ).toBeVisible();
  await page.getByRole("button", { name: /Interrupted call/ }).click();
  await expect(
    page.getByRole("heading", { name: "Incomplete trace calls" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Back to intake" }).click();
  await expect(page.getByText(/XML loaded in memory/)).toBeVisible();
});

test("Integrity control dashboard recovers after API interruption on a phone", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route(
    "**/api/intake/integrity",
    (route) =>
      route.fulfill({ status: 503, json: { detail: "Local checks offline" } }),
    { times: 1 },
  );
  await page.goto("/intake#integrity");
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "Local checks offline",
  );
  await page.getByRole("button", { name: "Retry" }).click();
  await page.getByRole("button", { name: /Complete image/ }).click();
  await expect(
    page.getByRole("heading", { name: "Structure verified" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Run again" }).click();
  await expect(
    page.getByText("All results as expected", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
