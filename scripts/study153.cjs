// Check the real offline page. Never visit the network or query a model.
const { expect } = require("@playwright/test");
const { chromium, firefox, webkit } = require("playwright");
const { readFileSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");

const file = pathToFileURL(
  resolve(process.argv[2] || "demo/interactive/index.html"),
).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");

async function check(engine) {
  const browser = await engine.launch(
    engine === firefox && process.env.RI_FIREFOX_HOME
      ? {
          env: {
            ...process.env,
            CFFIXED_USER_HOME: process.env.RI_FIREFOX_HOME,
          },
        }
      : {},
  );
  const issues = [];
  try {
    const page = await browser.newPage({ reducedMotion: "reduce" });
    page.on("pageerror", (e) => issues.push(e.message));
    await page.route(/^https?:/, (r) => {
      issues.push("Unexpected network request");
      return r.abort();
    });
    await page.goto(file + "#ai-evaluation");
    const main = page.locator('main[data-exercise="ai-evaluation"]');
    await expect(main).toBeVisible();
    if (engine === chromium) await page.addScriptTag({ content: axe });
    const press = (name) =>
      main.getByRole("button", { name, exact: true }).press("Enter");
    const audit = async () => {
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        ),
      ).toBeLessThanOrEqual(0);
      if (engine === chromium) {
        const violations = await page.evaluate(async () =>
          (
            await axe.run(
              document.querySelector('main[data-exercise="ai-evaluation"]'),
            )
          ).violations.map((v) => [
            v.id,
            v.nodes[0].target,
            v.nodes[0].failureSummary,
          ]),
        );
        expect(violations).toEqual([]);
      }
    };
    for (const [width, theme] of [
      [320, "light"],
      [390, "dark"],
      [1360, "light"],
      [1360, "dark"],
    ]) {
      await page.setViewportSize({ width, height: 844 });
      await page.evaluate(
        (t) => (document.documentElement.dataset.theme = t),
        theme,
      );
      await press("Compare assistants");
      await press("7 · Split");
      await expect(
        main.getByRole("row", { name: /Qwen 3.5 27B/ }),
      ).toContainText("7/8");
      await expect(
        main.getByRole("row", { name: /Claude Sonnet/ }),
      ).toContainText("8/8");
      await expect(main).toContainText("false alarm");
      await expect(main.locator("tbody tr")).toHaveCount(6);
      await audit();
      await press("4");
      await expect(main.getByRole("status")).toContainText(
        "exposes a difference",
      );
      await main.getByRole("combobox").selectOption("A");
      await expect(main.getByRole("status")).toContainText(
        "gives the required total",
      );
      await press("Confidence");
      await expect(main).toContainText("73/91 correct · 80.2%");
      await expect(main).toContainText("Brier score · 0.1506");
      await main.getByRole("combobox").selectOption("Parking");
      await expect(main.getByRole("status")).toContainText("2 gains, 0 losses");
      await main.locator("summary").press("Enter");
      await expect(main.getByText(/R20612 · 27 minutes/)).toBeVisible();
      await expect(main.getByText(/R72682 · 16 minutes/)).toBeVisible();
      await main.getByRole("combobox").selectOption("Utilities");
      await expect(main.getByRole("status")).toContainText("0 gains, 0 losses");
      await audit();
      await press("Failure types");
      await expect(main.locator("summary")).toHaveCount(4);
      for (const heading of await main.locator("summary").all())
        await heading.press("Enter");
      await expect(main).toContainText("R29911");
      await audit();
      await press("Blind challenge");
      await press("Generate a receipt");
      const card = main.getByRole("article");
      await expect(card.getByRole("status")).toBeEmpty();
      await expect(card.getByRole("button", { name: "PASS" })).toBeFocused();
      const [units, program] = (await card.locator("p").first().innerText())
        .match(/\d+/g)
        .map(Number);
      for (const name of ["PASS", "HOLD"]) {
        await expect(
          card.getByRole("button", { name }),
        ).toHaveAccessibleDescription(
          new RegExp(units + " units.*Program " + program),
        );
      }
      const correct = 900 + 17 * (units - 100);
      await press(program === correct ? "PASS" : "HOLD");
      await expect(card.getByRole("status")).toContainText("Correct");
      await expect(
        card.getByRole("button", { name: "Try another" }),
      ).toBeFocused();
      await expect(card.getByRole("status")).toContainText(String(correct));
      await expect(
        card.getByRole("button", { name: "Try another" }),
      ).toHaveAccessibleDescription(/Correct/);
      await expect(card.getByRole("button", { name: "HOLD" })).toBeDisabled();
      await main.locator("summary").press("Enter");
      await audit();
      await press("Try another");
      await expect(card.getByRole("status")).toBeEmpty();
    }
    expect(issues).toEqual([]);
    console.log(
      engine.name() + " · 16 AI views and offline interactions passed",
    );
  } finally {
    await browser.close();
  }
}

(async () => {
  for (const engine of [chromium, firefox, webkit]) await check(engine);
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
