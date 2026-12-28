const { chromium } = require("playwright");
const { readFileSync, writeFileSync, mkdirSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const assert = require("node:assert/strict");
(async () => {
  mkdirSync(".local", { recursive: true });
  const file = pathToFileURL(resolve("demo/interactive/index.html")).href;
  const b = await chromium.launch();
  try {
    const log = [];
    const page = await b.newPage({ reducedMotion: "reduce" });
    const requests = [],
      errors = [];
    page.on("request", (r) => {
      if (/^https?:/.test(r.url())) requests.push(r.url());
    });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route(/^https?:/, (r) => r.abort());
    await page.goto(file);
    await page.addScriptTag({
      content: readFileSync(require.resolve("axe-core/axe.min.js"), "utf8"),
    });
    for (const width of [320, 390, 1360]) {
      await page.setViewportSize({ width, height: 800 });
      for (const theme of ["light", "dark"]) {
        if ((await page.locator("html").getAttribute("data-theme")) !== theme)
          await page.locator(".st-static button").click();
        assert.equal(
          await page.locator("html").getAttribute("data-theme"),
          theme,
        );
        for (const dest of [
          "home",
          "case-review",
          "evidence-assertion",
          "evidence-bill",
          "evidence-build",
          "evidence-decision",
          "evidence-refund",

          "proof-lab",
          "system-trace",
          "parcel",
          "race",
          "model-test",
          "second-opinion",
          "model-study",
          "java",
          "java-reveal",
          "rebate",
          "rebate-reveal",
          "java-baseline",
          "java-candidate",
          "java-control",
          "java-regression",
          "java-repair",
          "rebate-baseline",
          "rebate-candidate",
          "rebate-control",
          "rebate-regression",
          "rebate-repair",
          "effectiveness",
          "ai-challenge",
          "ai-answer",
          "compare",
          "counsel",
          "incident",
          "canary",
          "blind",
          "proofs",
          "systems",
          "dossier",
          "decision",
          "impact",
          "simulator",
          "challenge",
          "architecture",
          "report",
          "executive",
          "developer",
          "qa",
          "guide",
        ]) {
          const state =
            dest === "guide"
              ? "decision"
              : dest === "ai-answer"
                ? "ai-challenge"
                : dest.replace(/-reveal$/, "");
          await page.evaluate((v) => (location.hash = v), state);
          if (
            /^(java|rebate)(-|$)/.test(state) ||
            [
              "home",
              "case-review",
              "evidence-assertion",
              "evidence-bill",
              "evidence-build",
              "evidence-decision",
              "evidence-refund",

              "proof-lab",
              "system-trace",
              "parcel",
              "race",
              "model-test",
              "second-opinion",
              "model-study",
              "effectiveness",
              "ai-challenge",
              "compare",
              "counsel",
            ].includes(state)
          ) {
            const root = page.locator('main[data-exercise="' + state + '"]');
            await root.waitFor();
            if (dest.endsWith("-reveal")) {
              await root
                .getByRole("button", { name: "Ship this build" })
                .click();
              await root.locator('[data-result="released"]').waitFor();
            } else if (dest === "ai-answer") {
              await root
                .getByRole("button", { name: "Hold", exact: true })
                .click();
              await root.locator("[data-answer]").waitFor();
            } else if (state === "effectiveness") {
              await root.getByRole("button", { name: "Select all" }).click();
              await root.getByText("2 of 2 detected").waitFor();
              await root.locator("summary").first().click();
            } else if (state.endsWith("-repair")) {
              await root.locator(".sx-details summary").click();
              await root.locator("[data-strength] summary").click();
              await root.locator("[data-strength] table").first().waitFor();
            } else if (state === "counsel") {
              await root.getByText("Next calculation step").click();
              await root.getByText("Next calculation step").click();
              await root.getByText("PASS → REVIEW").waitFor();
            }
          } else if (
            [
              "incident",
              "canary",
              "blind",
              "proofs",
              "systems",
              "dossier",
            ].includes(state)
          )
            await page.locator('main[data-incident="' + state + '"]').waitFor();
          else
            await page.waitForFunction(
              (k) =>
                document
                  .querySelector(".st-content")
                  ?.getAttribute("aria-label") === k,
              {
                decision: "Your call",
                impact: "Impact graph",
                simulator: "Simulator",
                challenge: "You vs. AI",
                architecture: "Architecture",
                report: "Report",
                executive: "Executive",
                developer: "Developer",
                qa: "QA engineer",
              }[state],
            );
          if (dest === "guide")
            await page.getByRole("button", { name: "Guided review" }).click();
          await page.evaluate(() => document.fonts.ready);
          if (dest === "guide") await page.locator("dialog[open]").waitFor();
          const row = await page.evaluate(async () => {
            const result = await window.axe.run({
              runOnly: {
                type: "tag",
                values: [
                  "wcag2a",
                  "wcag2aa",
                  "wcag21a",
                  "wcag21aa",
                  "wcag22aa",
                ],
              },
            });
            return {
              overflow: document.documentElement.scrollWidth - innerWidth,
              violations: result.violations.map((v) => [
                v.id,
                v.nodes.map((n) => n.target),
              ]),
              incomplete: result.incomplete.map((i) => i.id),
            };
          });
          log.push({ theme, width, dest, ...row });
          if (dest === "guide") await page.keyboard.press("Escape");
        }
      }
    }
    writeFileSync(
      ".local/portable-audit.json",
      JSON.stringify({ log, requests, errors }, null, 2),
    );
    console.log(log.length, "offline checks");
    assert.deepEqual(
      log.filter(
        (r) =>
          r.overflow ||
          r.violations.length ||
          r.incomplete.some((v) => v !== "color-contrast"),
      ),
      [],
    );
    assert.deepEqual(requests, []);
    assert.deepEqual(errors, []);
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
