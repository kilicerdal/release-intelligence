import { expect, test, type Page } from "@playwright/test";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { readFile } from "node:fs/promises";
import {
  analyze,
  allEvidence,
  centsFor,
  verdict,
} from "../app/challenge/evidence14";
import measured from "../evaluation/v14/calibration.json";

const offline = pathToFileURL(resolve("demo/interactive/index.html")).href;
const button = (p: Page, name: string | RegExp) =>
  p.getByRole("button", { name, exact: typeof name === "string" });
const picks = (p: Page) => p.locator("main .rv-option");

test("Every evidence subset has exactly the shortest valid explanations", async () => {
  const bits = (v: number) => v.toString(2).replaceAll("0", "").length;
  const masks = Array.from({ length: allEvidence + 1 }, (_, i) => i);
  // Independent truth table. Contract, commits, assertion, repair and sweep
  // plus one of two routes to the wrong observed result.
  const ok = (m: number) => (m & 87) === 87 && !!(m & 40);
  for (const mask of masks) {
    const result = analyze(mask);
    expect(result.complete).toBe(ok(mask));
    const valid = masks.filter((m) =>
      ok(mask) ? (m & mask) === m && ok(m) : !(m & mask) && ok(m | mask),
    );
    const min = Math.min(...valid.map(bits));
    expect(
      result.options.map((ids) => ids.reduce((v, i) => v | (1 << i), 0)),
    ).toEqual(valid.filter((m) => bits(m) === min));
    expect(result.redundant).toEqual(
      Array.from({ length: 8 }, (_, i) => i).filter(
        (i) => mask & (1 << i) && ok(mask ^ (1 << i)),
      ),
    );
  }
});

test("Bill calculations and all four assisted outcomes have independent controls", async () => {
  for (let n = 1; n <= 500; n++) {
    const bill = centsFor(n);
    const expected =
      n <= 50 ? n * 7 : n <= 100 ? 350 + (n - 50) * 11 : 900 + (n - 100) * 17;
    expect(bill).toEqual({
      rule: expected,
      control: expected,
      fault: expected - (n > 50 ? 4 : 0),
    });
  }
  for (const n of [-1, 0, 0.5, 501, NaN]) expect(() => centsFor(n)).toThrow();
  expect([
    verdict(false, true),
    verdict(true, false),
    verdict(true, true),
    verdict(false, false),
  ]).toEqual([
    "Corrected an error",
    "Introduced an error",
    "Stayed correct",
    "Stayed incorrect",
  ]);
});

for (const [edition, path, width] of [
  ["Offline", offline, 320],
  ["Dashboard", "/challenge", 1340],
] as const) {
  test.describe(edition + " workshop", () => {
    test.beforeEach(async ({ page }) => {
      await page.setViewportSize({ width, height: 810 });
    });
    test.afterEach(async ({ page }) => {
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        ),
      ).toBe(0);
    });
    test("Complete by keyboard, change one answer and export the original assessment", async ({
      page,
      browserName,
    }) => {
      const outbound: string[] = [];
      if (edition === "Offline")
        await page.route(/^https?:/, (r) => {
          outbound.push(r.request().url());
          return r.abort();
        });
      await page.goto(path + "#case-review");
      await expect(picks(page)).toHaveCount(2);
      await expect(picks(page).first()).toHaveAccessibleName("Ship the change");
      await expect(picks(page).last()).toHaveAccessibleName(
        "Hold for a tie case",
      );
      await expect(picks(page).first().locator("span")).toBeVisible();
      await expect(picks(page).locator("span")).toHaveText(["A", "B"]);
      const note = "Verify the lock and preserve valid refunds.";
      for (const [i, answer] of [0, 0, 2, 1, 1].entries()) {
        if (i === 2) {
          const next = button(page, "Advance transaction");
          const progress = page.locator("main #review-progress");
          await expect(progress).toHaveAttribute("role", "status");
          await expect(progress).toHaveAttribute("aria-atomic", "true");
          for (const message of [
            "Recorded event 1 of 4. Both sessions read $100.",
            "Recorded event 2 of 4. Wallet subtracts $60 and holds the lock.",
            "Recorded event 3 of 4. Portal requests $50 and waits.",
          ]) {
            await expect(progress).toHaveText(message);
            await next.press("Space");
          }
          const question = page.getByRole("heading", {
            name: "Choose the strongest answer",
          });
          await expect(question).toBeFocused();
          await expect(question).toHaveAccessibleDescription(
            "Recorded event 4 of 4. Wallet commits. The portal resumes.",
          );
          await expect(progress).toHaveCount(0);
          // macOS WebKit uses Option+Tab to include buttons in focus traversal.
          const macWebKit =
            process.platform === "darwin" && browserName === "webkit";
          await page.keyboard.press(macWebKit ? "Alt+Tab" : "Tab");
          await expect(picks(page).first()).toBeFocused();
        }
        if (i === 4)
          await page.getByLabel(/Reason for the release owner/).fill(note);
        await picks(page).nth(answer).press("Enter");
        await button(page, i === 4 ? "View my report" : "Next chapter").press(
          "Enter",
        );
      }
      await expect(
        page.getByRole("heading", { name: "4 of 5 decisions supported" }),
      ).toBeFocused();
      await button(page, "Retry Green build").press("Enter");
      await picks(page).nth(1).press("Enter");
      await button(page, "View my report").press("Enter");
      await expect(
        page.getByRole("heading", { name: "5 of 5 decisions supported" }),
      ).toBeFocused();
      const got = page.waitForEvent("download");
      await button(page, "Save my report").press("Enter");
      const result = JSON.parse(
        await readFile(await (await got).path(), "utf8"),
      );
      expect(result).toMatchObject({
        format: "ri-practice-1",
        first: 4,
        current: 5,
        note,
      });
      expect(result.rows[0]).toMatchObject({
        assessment: "Corrected",
        original: "Ship the change",
        final: "Hold for a tie case",
      });
      expect(result.rows).toHaveLength(5);
      await page.reload();
      await expect(page.locator(".rv-quote")).toContainText(note);
      await expect(page.locator(".rv-finish")).toContainText(
        "First call · Ship the change",
      );
      await page.evaluate(() => {
        window.print = () => document.body.setAttribute("data-print", "called");
      });
      await button(page, "Print or save as PDF").click();
      await expect(page.locator("body")).toHaveAttribute(
        "data-print",
        "called",
      );
      await page.emulateMedia({ media: "print" });
      await expect(page.locator("header").first()).toBeHidden();
      await expect(page.locator(".rv-finish button:visible")).toHaveCount(0);
      await expect(page.locator(".rv-finish .rv-sheet:visible")).toHaveCount(5);
      await expect(page.locator(".rv-quote")).toBeVisible();
      await page.emulateMedia({ media: "screen" });
      await button(page, "Start a new review").click();
      await expect(button(page, "Keep my review")).toBeFocused();
      await expect(button(page, "Keep my review")).toHaveAccessibleDescription(
        "This removes your answers, corrections and note from this tab. Save your report first if you want a copy.",
      );
      await page.keyboard.press("Escape");
      await expect(button(page, "Start a new review")).toBeFocused();
      await button(page, "Start a new review").click();
      await button(page, "Clear answers and restart").click();
      await page.reload();
      await expect(picks(page)).toHaveCount(2);
      await expect(page.locator("main")).not.toContainText(note);
      expect(outbound).toEqual([]);
    });
    test("Two independent records support the same failure and either one restores it", async ({
      page,
    }) => {
      await page.goto(path + "#proof-lab");
      const status = page.locator("main [role=status]");
      await expect(status).toContainText("Minimum set · 6 items");
      await page.getByRole("checkbox", { name: /Failure report/ }).uncheck();
      await expect(status).toContainText("4 of 4 supported");
      await page.getByRole("checkbox", { name: /Execution trace/ }).uncheck();
      await expect(status).toContainText("Minimum to restore · 1 items");
      await expect(picks(page)).toHaveCount(2);
      await picks(page).last().press("Enter");
      await expect(status).toContainText("4 of 4 supported");
      await button(page, "Clear evidence").click();
      await expect(status).toContainText("0 of 4 supported");
      await picks(page).first().click();
      await expect(page.locator("main input:checked")).toHaveCount(6);
      await expect(status).toContainText("4 of 4 supported");
    });
    test("An invented expectation, a weak input and an effective boundary have different outcomes", async ({
      page,
    }) => {
      await page.goto(path + "#model-test");
      const run = button(page, "Run both programs"),
        units = page.getByLabel("Units", { exact: true }),
        amount = page.getByLabel("Expected bill ($)");
      await run.click();
      await expect(page.locator("main")).toContainText(
        "reference program fails",
      );
      await expect(page.locator("main")).toContainText("$17.46");
      await amount.fill("17.50");
      await run.click();
      await expect(page.locator("main")).toContainText("isolates the defect");
      await units.fill("50");
      await amount.fill("3.50");
      await run.click();
      await expect(page.locator("main")).toContainText("defect escaped");
      await units.fill("51");
      await amount.fill("3.61");
      await run.click();
      await expect(page.locator("main")).toContainText("isolates the defect");
      await units.fill("501");
      await run.click();
      await expect(page.locator("main").getByRole("alert")).toContainText(
        "1–500",
      );
      await button(page, "Restore suggestion").click();
      await expect(amount).toHaveValue("16.30");
      await expect(page.locator("main").getByRole("alert")).toHaveCount(0);
    });
    test("Confidence and blind first decisions stay private, including unsafe advice", async ({
      page,
    }) => {
      await page.goto(path + "#second-opinion");
      for (const [i, row] of measured.rows.slice(0, 5).entries()) {
        const first = i === 0 ? "HOLD" : row.answer;
        await expect(page.locator("main")).not.toContainText("Qwen suggested");
        if (i === 0) await page.getByRole("slider").press("Home");
        await button(page, "First · " + first).click();
        const advice = row.replies.direct.action;
        await expect(page.locator("main")).toContainText(
          "Qwen suggested " + advice,
        );
        await button(page, "Final · " + advice).click();
        await expect(page.locator("main")).toContainText(
          verdict(first === row.answer, advice === row.answer),
        );
        if (i < 4) await button(page, "Next receipt").click();
      }
      await expect(
        page.getByRole("heading", { name: "Introduced an error" }),
      ).toBeVisible();
      await page.getByText("Review changes in confidence").click();
      await expect(page.locator("main")).toContainText("HOLD 0%");
      await page.reload();
      await expect(page.locator("main")).toContainText("0 of 24");
      await expect(page.locator("main")).not.toContainText("Qwen suggested");
    });
    test("Calibration separates repeated prompts and shows direct observations", async ({
      page,
    }) => {
      await page.goto(path + "#model-study");
      await expect(page.locator("main")).toContainText("21/24 correct");
      await expect(page.locator("main")).toContainText("13/24");
      await page
        .getByRole("combobox", { name: "Compare a receipt" })
        .selectOption("U05");
      await page.getByText("Read the original prompts and replies").click();
      await expect(page.locator("main pre")).toHaveCount(3);
      await expect(page.locator("main pre").first()).toContainText("PASS");
    });
  });
}
