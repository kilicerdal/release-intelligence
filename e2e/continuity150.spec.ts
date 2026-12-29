import { test, expect, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const file = pathToFileURL(resolve("demo/interactive/index.html")).href;
const repository = "https://github.com/kilicerdal/release-intelligence";
const sources = repository + "/blob/70349e67b9a913e636b167fb3073023f8eac30d5/";
const links = [
  ["build", "Trace the two passing tests", "The required test is missing."],
  ["assertion", "Compare the two JUnit methods", "Observed 10¢."],
  [
    "refund",
    "Read the refund journal",
    "The balance went from $40.00 to −$10.00.",
  ],
  ["bill", "Check the model’s arithmetic", "$17.50 required"],
  [
    "decision",
    "Inspect the release conditions",
    "only a simulation of the refund repair is available.",
  ],
] as const;
const byButton = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });

test("Dashboard keeps review controls inert until client listeners are ready", async ({
  page,
}) => {
  let release!: () => void;
  const scripts = new Promise<void>((resolve) => {
    release = resolve;
  });
  let held = 0;
  await page.route(/\/_next\/static\/.*\.js/, async (route) => {
    held++;
    await scripts;
    await route.continue();
  });
  try {
    await page.goto("/challenge?run=17#case-review", {
      waitUntil: "domcontentloaded",
    });
    const shell = page.locator("[data-review-ready]");
    await expect(shell.locator(".rv-byline")).toContainText(
      "Built by Erdal Kilic",
    );
    expect(held).toBeGreaterThan(0);
    await expect(shell).toHaveAttribute("aria-busy", "true");
    await expect(shell).toHaveJSProperty("inert", true);
    const choice = shell.locator(".rv-option").first();
    await choice.focus();
    await expect(choice).not.toBeFocused();
    release();
    await expect(shell).toHaveAttribute("data-review-ready", "true");
    await expect(shell).toHaveAttribute("aria-busy", "false");
    await expect(shell).toHaveJSProperty("inert", false);
    await expect(page.getByRole("main")).toBeFocused();
    await expect(
      page.getByRole("link", { name: "Release decision", exact: true }),
    ).toHaveAttribute("href", "/decision?run=17");
    await byButton(page, "Ship the change").press("Enter");
    await expect(
      page.getByRole("link", {
        name: "Trace the two passing tests",
        exact: true,
      }),
    ).toHaveAttribute("href", "#evidence-build");
  } finally {
    release();
  }
});

for (const [edition, base] of [
  ["Dashboard", "/challenge?run=17"],
  ["Offline", file],
] as const) {
  test(
    edition +
      " shows why a passing suite and a failing suite both block before the repair",
    async ({ page }) => {
      await page.setViewportSize({ width: 320, height: 800 });
      await page.goto(base + "#evidence-build");
      const view = page.locator('main[data-exercise="evidence-build"]');
      const status = view.getByRole("status");
      await expect(status).toHaveText(
        "Original tests. 2 of 2 tests passed. BLOCK, exit 1. The required test is missing.",
      );
      await expect(view).toContainText("rewards.RebateTest::roundHalfUp");
      await expect(
        view.getByRole("link", { name: "Trace the architecture" }),
      ).toHaveAttribute(
        "href",
        edition === "Offline" ? "#system-trace" : "/architecture?run=17",
      );
      await expect(
        view.getByRole("link", { name: "Inspect the green build" }),
      ).toHaveAttribute(
        "href",
        edition === "Offline"
          ? "#rebate-candidate"
          : "/regression?run=17#rebate-candidate",
      );
      const revision = view.locator(".rv-ink small");
      await expect(revision).toContainText("4fa02f0e");
      await byButton(page, "Add the assertion").press("Enter");
      await expect(status).toHaveText(
        "Add the assertion. 2 of 3 tests passed. BLOCK, exit 1. The required test failed.",
      );
      await expect(revision).toContainText("4fa02f0e");
      await expect(view).toContainText("expected 11¢ and observed 10¢");
      await byButton(page, "Repair the code").press("Space");
      await expect(status).toHaveText(
        "Repair the code. 3 of 3 tests passed. Review, exit 3. The repair is ready for review.",
      );
      await expect(revision).toContainText("61c49943");
      await byButton(page, "Restart comparison").press("Enter");
      await expect(status).toContainText("The required test is missing.");
      await page.getByText("Source records").click();
      await expect(view.locator("details pre")).toHaveCount(3);
      const implementation = view.getByRole("region", {
        name: "Implementation",
      });
      for (const [language, path] of [
        ["Java · Assert", "evaluation/v15.0/rebate/RebateTest.java#L15-L19"],
        ["Python · Check", "scripts/regression129.py#L50-L111"],
        ["TypeScript · Compare", "app/architecture/Trace.tsx#L39-L69"],
      ]) {
        const source = implementation.getByRole("link", { name: language });
        await expect(source).toHaveAttribute("href", sources + path);
        await expect(source).toHaveAttribute("target", "_blank");
        await expect(source).toHaveAttribute("rel", "noopener noreferrer");
      }
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(320);
    },
  );
  test(
    edition +
      " chapter and report links preserve first choices, notes and return navigation with storage blocked",
    async ({ page }) => {
      const requests: string[] = [];
      if (edition === "Offline")
        await page.route(/^https?:/, (route) => {
          requests.push(route.request().url());
          return route.abort();
        });
      await page.addInitScript(() => {
        Object.defineProperty(window, "sessionStorage", {
          get() {
            throw new DOMException("Unavailable", "SecurityError");
          },
        });
      });
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(base + "#case-review");
      const note = "Check both writers together.";
      const main = page.getByRole("main");
      await expect(main.locator(".rv-byline")).toContainText(
        "Built by Erdal Kilic",
      );
      if (edition === "Offline") {
        const choices = main.locator(".rv-option");
        await expect(choices).toHaveCount(2);
        await expect(choices.first()).toBeInViewport({ ratio: 1 });
        await expect(choices.last()).toBeInViewport({ ratio: 1 });
        expect(await page.evaluate(() => window.scrollY)).toBe(0);
      }
      async function inspect(i: number, report: boolean) {
        const [slug, label, expected] = links[i];
        const link = main.getByRole("link", { name: label, exact: true });
        await expect(link).toHaveAttribute("href", "#evidence-" + slug);
        await link.press("Enter");
        await expect(page).toHaveURL(base + "#evidence-" + slug);
        await expect(main).toHaveAttribute("data-exercise", "evidence-" + slug);
        await expect(main).toBeFocused();
        await expect(main).toContainText(expected);
        await expect(main).not.toContainText(note);
        await main.getByText("Source records").click();
        await expect(main.locator("details pre").first()).toContainText(
          "evaluation/",
        );
        if (report)
          await main
            .getByRole("link", { name: "Back to my review" })
            .press("Enter");
        else await page.goBack();
        await expect(main).toHaveAttribute("data-exercise", "case-review");
        await expect(page).toHaveURL(base + "#case-review");
        if (report) await expect(main.locator(".rv-quote")).toContainText(note);
        else await expect(main.locator(".rv-sheet")).toContainText("Your call");
      }
      for (const [i, answer] of [0, 0, 2, 1, 1].entries()) {
        await expect(main.locator(".rv-trace-link")).toHaveCount(0);
        if (i === 2)
          for (let step = 0; step < 3; step++)
            await byButton(page, "Advance transaction").press("Space");
        if (i === 4)
          await page.getByLabel(/Reason for the release owner/).fill(note);
        await main.locator(".rv-option").nth(answer).press("Enter");
        await inspect(i, false);
        await byButton(page, i === 4 ? "View my report" : "Next chapter").press(
          "Enter",
        );
      }
      await byButton(page, "Retry Green build").press("Enter");
      await main.locator(".rv-option").last().click();
      await byButton(page, "View my report").press("Enter");
      for (let i = 0; i < links.length; i++) await inspect(i, true);
      await expect(main).toContainText("First call · Ship the change");
      await expect(main.locator(".rv-byline")).toContainText(
        "Built by Erdal Kilic",
      );
      const download = page.waitForEvent("download");
      await byButton(page, "Save my report").click();
      const saved = JSON.parse(
        await readFile(await (await download).path(), "utf8"),
      );
      expect(saved).toMatchObject({
        first: 4,
        current: 5,
        note,
        tool: {
          name: "Release Intelligence",
          author: "Erdal Kilic",
          repository,
        },
      });
      for (const [i, [slug]] of links.entries()) {
        const record = saved.rows[i].evidence;
        expect(record.offline).toBe("#evidence-" + slug);
        expect(record.dashboard).toBe("/challenge#evidence-" + slug);
        expect(record.sources.length).toBeGreaterThan(0);
        expect(record.code.length).toBeGreaterThan(0);
        for (const { file, lines, url } of [
          ...record.code,
          ...record.sources,
        ]) {
          expect(file).toMatch(
            /^(scripts|evaluation|app|assurance)\/[\w./-]+$/,
          );
          expect(file).not.toContain("..");
          expect(url).toBe(sources + file + "#" + lines);
          expect(lines).toMatch(/^L[1-9]\d*(-L[1-9]\d*)?$/);
          const [start, end = start] = lines.slice(1).split("-L").map(Number);
          const content = await readFile(file, "utf8");
          expect(start).toBeLessThanOrEqual(end);
          expect(end).toBeLessThanOrEqual(content.trimEnd().split("\n").length);
        }
        for (const { file, pointer } of record.sources) {
          expect(file).toMatch(/^evaluation\/[\w./-]+\.json$/);
          expect(file).not.toContain("..");
          let value = JSON.parse(await readFile(file, "utf8"));
          for (const segment of pointer.slice(1).split("/"))
            value = value[segment];
          expect(value).toBeDefined();
        }
      }
      await page.emulateMedia({ media: "print" });
      await expect(main.locator(".rv-byline")).toBeVisible();
      await expect(main.locator(".rv-byline a")).toBeHidden();
      await expect(main.locator(".rv-trace-link:visible")).toHaveCount(0);
      await expect(main.locator(".rv-paper-id:visible")).toHaveText(
        links.map(([slug]) => "#evidence-" + slug),
      );
      await page.emulateMedia({ media: "screen" });
      expect(requests).toEqual([]);
    },
  );
}
test("Offline route changes replace and name the focused landmark before the next keyboard action", async ({
  page,
}) => {
  await page.goto(file);
  await page
    .getByRole("link", { name: "Review the Java change" })
    .press("Enter");
  const main = page.getByRole("main");
  await expect(main).toHaveAccessibleName("A book returned on February 29");
  const previous = await main.elementHandle();
  await page.getByRole("link", { name: "Test explorer" }).press("Enter");
  await expect(main).toBeFocused();
  await expect(main).toHaveAccessibleName("Which defects escape your suite?");
  expect(await previous.evaluate((node) => node.isConnected)).toBe(false);
  await byButton(page, "Select all").press("Space");
  await main
    .getByRole("link", { name: /Inspect the failing build/ })
    .first()
    .press("Enter");
  await expect(main).toHaveAttribute("data-exercise", "java-regression");
  await page.goBack();
  await expect(main).toHaveAccessibleName("Which defects escape your suite?");
  await expect(main).toBeFocused();
  await expect(page.getByRole("status")).toContainText("Selected 6 of 6 tests");
});
