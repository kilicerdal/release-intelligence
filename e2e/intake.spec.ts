import { expect, test, type Page } from "@playwright/test";
import harbor from "../evaluation/intake/harbor.json";
import { checkInitialControl } from "./hydration";

async function action(page: Page, role: string, reviewer: string) {
  await page.getByLabel("Reviewer alias").fill(reviewer);
  await page
    .getByLabel("Reason and evidence reference")
    .fill("Checked the rehearsal evidence for this revision.");
  await page
    .getByRole("button", { name: "Record " + role + " action" })
    .click();
}

test("two reviewers resolve a blocked release and reconstruct the original approval after a later failure", async ({
  page,
}) => {
  await page.goto("/intake");
  await page.getByRole("button", { name: "Continue to mapping" }).click();
  await page.getByRole("button", { name: "Check evidence" }).click();
  await expect(
    page.getByRole("heading", { name: "2 of 3 checks passed" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Continue to review" }).click();
  await page.getByRole("button", { name: "Save private review" }).click();
  await expect(page).toHaveURL(/ticket=[a-f0-9-]+#review/);
  await expect(page.getByRole("heading", { name: "Blocked" })).toBeVisible();
  await action(page, "Engineering", "morgan");
  await page.getByLabel("Follow-up owner").fill("retail");
  await action(page, "QA", "alex");
  await expect(
    page.getByRole("heading", { name: "Awaiting approval" }),
  ).toBeVisible();
  await action(page, "QA", "alex");
  await expect(page.getByText("Current review · Event 4 of 4")).toBeVisible();
  await action(page, "Engineering", "alex");
  await expect(page.locator("main").getByRole("alert")).toContainText(
    "Two distinct reviewers",
  );
  await action(page, "Engineering", "morgan");
  await expect(page.getByRole("heading", { name: "Cleared" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Cleared" })).toBeVisible();
  await page
    .getByRole("combobox", { name: "Action", exact: true })
    .selectOption("Evidence");
  const failure = harbor.report
    .replace('skipped="1"', 'failures="1"')
    .replace("<skipped/>", "<failure/>");
  await page.getByLabel("New JUnit XML").setInputFiles({
    name: "failed.xml",
    mimeType: "application/xml",
    buffer: Buffer.from(failure),
  });
  await action(page, "QA", "alex");
  await expect(
    page.getByText("CAT-34 has failure evidence").first(),
  ).toBeVisible();
  await page.getByLabel("Event position").selectOption("5");
  await expect(page.getByRole("heading", { name: "Cleared" })).toBeVisible();
  await expect(page.getByText("CAT-34 has failure evidence")).toHaveCount(0);
  await expect(page.getByLabel("Reviewer alias")).toHaveCount(0);
  await page.getByRole("button", { name: "Return to latest" }).click();
  await expect(page.getByRole("heading", { name: "Blocked" })).toBeVisible();
});

test("map a different JUnit suite on a small screen and catch a missing check", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/intake");
  await page.getByRole("button", { name: /Your JUnit XML/ }).click();
  await page.getByLabel("JUnit report").setInputFiles({
    name: "custom.xml",
    mimeType: "application/xml",
    buffer: Buffer.from(
      '<testsuite tests="1"><testcase classname="desk.Price" name="tax"/></testsuite>',
    ),
  });
  // Select the first editable field as soon as the mapping becomes available.
  // Navigation must not take focus back on a subsequent animation frame.
  await page.evaluate(() => {
    const observer = new MutationObserver(() => {
      const first = document.querySelector<HTMLInputElement>(
        'main[data-intake="mapping"] input:not([type="file"]):enabled',
      );
      if (!first) return;
      observer.disconnect();
      first.focus();
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributeFilter: ["disabled"],
    });
  });
  await page.getByRole("button", { name: "Continue to mapping" }).click();
  const repository = page.getByLabel("Repository");
  await expect(repository).toBeEditable();
  await page.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
  await expect(repository).toBeFocused();
  await page.keyboard.insertText("example/shop");
  await expect(repository).toHaveValue("example/shop");
  await page.getByLabel("Revision").fill("build-1");
  await page.getByLabel("Changed paths").fill("shop/tax.py");
  await page.getByLabel("Key", { exact: true }).fill("PAY-22");
  await page.getByLabel("Expected behavior").fill("Apply tax before discount");
  await page.getByLabel("Files or directories").fill("shop/");
  await page
    .getByLabel("Required test IDs")
    .fill("desk.Price::tax\ndesk.Price::discount");
  const preview = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname === "/api/intake/preview",
  );
  await page.getByRole("button", { name: "Check evidence" }).click();
  const response = await preview;
  expect(response.request().postDataJSON()).toMatchObject({
    changed: ["shop/tax.py"],
    revision: "build-1",
    policy: {
      repo: "example/shop",
      requirements: [
        {
          key: "PAY-22",
          title: "Apply tax before discount",
          paths: ["shop/"],
          tests: ["desk.Price::tax", "desk.Price::discount"],
        },
      ],
    },
  });
  expect(response.status()).toBe(200);
  expect((await response.json()).hard).toContain("PAY-22 has missing evidence");
  await expect(page.getByText("PAY-22 has missing evidence")).toBeVisible();
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 390);
});

test("a genuine upstream run maps without engine changes", async ({ page }) => {
  await page.goto("/intake");
  await page.getByRole("button", { name: /Python jsonschema/ }).click();
  await page.getByRole("button", { name: "Continue to mapping" }).click();
  await page.getByRole("button", { name: "Check evidence" }).click();
  await expect(
    page.getByRole("heading", { name: "41 of 41 checks passed" }),
  ).toBeVisible();
  await expect(page.getByText("VAL-14", { exact: true })).toBeVisible();
});

test("a later upstream hold blocks a linked review without rewriting its history", async ({
  page,
  request,
}) => {
  const source = {
    ...harbor,
    policy: { ...harbor.policy, repo: "example/inventory", dependencies: [] },
    revision: "2.4",
    report: harbor.report
      .replace('skipped="1"', 'skipped="0"')
      .replace("<skipped/>", ""),
  };
  const result = await request.post("/api/intake/open", { data: source });
  expect(result.status()).toBe(201);
  const { id } = await result.json();
  const attest = async (previous: number, role: string, kind: string) => {
    const response = await request.post("/api/intake/" + id, {
      data: {
        previous,
        role,
        kind,
        reviewer: role.toLowerCase(),
        reason: "Checked the independent upstream review.",
      },
    });
    expect(response.status()).toBe(201);
  };
  await attest(1, "QA", "Approve");
  await attest(2, "Engineering", "Approve");
  const start = page.getByRole("button", { name: "Continue to mapping" });
  await checkInitialControl(page, "/intake", start);
  await start.click();
  await page.getByRole("button", { name: "Check evidence" }).click();
  await page.getByRole("button", { name: "Continue to review" }).click();
  await page.getByRole("button", { name: "Save private review" }).click();
  await expect(page.getByText("Current review · Event 1 of 1")).toBeVisible();
  await page.getByLabel("Linked review ID").fill(id);
  await action(page, "Engineering", "morgan");
  await expect(page.getByText(/inventory@2.4 · Available/)).toBeVisible();
  await attest(3, "Engineering", "Hold");
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(page.getByText(/Recheck inventory@2.4/)).toBeVisible();
  await page.getByLabel("Event position").selectOption("2");
  await expect(
    page.getByText("Historical snapshot · Event 2 of 2"),
  ).toBeVisible();
  await expect(page.getByText(/Recheck inventory@2.4/)).toHaveCount(0);
});
