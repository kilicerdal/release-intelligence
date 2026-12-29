const { chromium } = require("playwright");
const { writeFileSync, mkdirSync } = require("node:fs");
const scenarios = [
  ["/architecture", 'main[data-exercise="system-trace"]'],
  ...[
    "case-review",
    "evidence-assertion",
    "evidence-bill",
    "evidence-build",
    "evidence-decision",
    "evidence-refund",

    "proof-lab",
    "parcel",
    "race",
    "model-test",
    "second-opinion",
    "model-study",
  ].map((key) => ["/challenge#" + key, 'main[data-exercise="' + key + '"]']),
  ...["baseline", "candidate", "control", "regression", "repair"]
    .flatMap((stage) => [stage, "rebate-" + stage])
    .map((tab) => [
      "/regression#" + tab,
      'main[data-regression="' + tab + '"]',
    ]),
  ["/decision?inspect=choices#review", 'main[data-decision="review"]'],
  ["/decision?inspect=database#review", 'main[data-decision="review"]'],
  ["/decision#present", 'main[data-slide="0"]'],
  ["/decision#present-merge", 'main[data-slide="1"]'],
  ["/decision#present-rule", 'main[data-slide="2"]'],
  ["/decision#present-impact", 'main[data-slide="3"]'],
  ["/decision#present-compare", 'main[data-slide="4"]'],
  ["/decision#present-repair", 'main[data-slide="5"]'],
  ...[
    "overview",
    "change",
    "assertion",
    "impact",
    "repair",
    "compare",
    "counsel",
    "database",
    "review",
  ].map((tab) => ["/decision#" + tab, 'main[data-decision="' + tab + '"]']),
  ...["case", "history", "tests", "systems", "models", "project"].map((tab) => [
    "/investigate#" + tab,
    'main[data-investigation="' + tab + '"]',
  ]),
  ["/start", ".ev-options"],
  ["/start?preview=directory", ".ev-options"],
  ["/start?preview=feedback", ".ev-options"],
  ["/judgment#holdout", "#holdout"],
  ...["incident", "canary", "blind", "proofs", "systems", "dossier"].map(
    (id) => ["/incident#" + id, 'main[data-incident="' + id + '"]'],
  ),
  ["/judgment", "#practice"],
  ...Object.entries({
    showcase: ["verdict", "trace", "incident", "models", "practice", "explore"],
    intake: ["source", "mapping", "evidence", "review", "integrity"],
    ledger: [
      "incident",
      "durability",
      "reconcile",
      "calendar",
      "currency",
      "rollout",
    ],
    research: ["judgment", "investigation", "suite", "quarantine"],
  }).flatMap(([area, views]) =>
    views.map((view) => [
      "/" + area + "#" + view,
      "main[data-" + area + '="' + view + '"]',
    ]),
  ),
  ...["decision", "retry", "evidence", "advice", "proof"].map((id) => [
    "/briefing#" + id,
    '[data-chapter="' + id + '"]',
  ]),
  ["/signals", ".sig-timeline"],
  ["/signals#compare", ".sig-comparison"],
  ["/signals#contract", ".sig-contract"],
  ["/signals#stability", ".sig-stability"],
  ["/signals#failures", ".sig-failures"],
  ["/benchmarks", ".bm-mutations"],
  ["/benchmarks#scale", ".bm-scale"],
  ["/benchmarks#java", ".bm-java"],
  ["/source", ".src-review"],
  ["/source#jobs", ".srp-jobs"],
  ["/source#identity", ".srp-record"],
  ["/trials", ".trial-scores"],
  ["/trials#cases/7", ".trial-cases"],
  ["/trials#import", ".trial-import"],
  ["/studio#executive", ".st-exposure"],
  ["/studio#developer", ".st-source"],
  ["/studio#qa", ".st-checkgrid"],
  ["/studio", ".st-case"],
  ["/studio#impact", ".st-map"],
  ["/studio#simulator", ".st-comparison"],
  ["/studio#challenge", ".st-picks"],
  ["/studio#architecture", ".st-map"],
  ["/studio#report", ".st-report"],
  ["/arena", ".arena-picks"],
  ["/arena#budget", ".arena-budget"],
  ["/arena#history", ".arena-history"],
  ["/engineering", ".eng-hall"],
  ["/engineering#drills", ".eng-track"],
  ["/engineering#performance", ".eng-delay"],
  ["/", ".banner"],
  ["/#map/SET-104", ".path"],
  ["/workbench", ".proofPanel"],
  ["/workbench#impact", ".pathLab"],
  ["/workbench#test-planner", ".statLine"],
  ["/workbench#ai-study", ".meterLab"],
  ["/reviews", ".stackLab"],
  ["/portal", ".portal"],
  ["/evaluation", ".scores"],
  ["/lab", ".rl-cover"],
  ["/lab#review", ".rl-code"],
  ["/lab#replay", ".rl-attempt"],
  ["/lab#study", ".rl-bars"],
  ["/lab#reliability", ".rl .rl-pad details"],
  ["/lab#policy", ".rl-options"],
];
(async () => {
  const browser = await chromium.launch();
  const results = [];
  try {
    for (const theme of ["light", "dark"])
      for (const width of [390, 1360]) {
        const page = await browser.newPage({
          baseURL: `http://127.0.0.1:${process.env.RI_WEB_PORT || 3000}`,
          viewport: { width, height: 900 },
          reducedMotion: "reduce",
        });
        await page.addInitScript((theme) => {
          if (location.protocol.startsWith("http"))
            localStorage.setItem("ri:theme", theme);
        }, theme);
        for (const [route, selector] of scenarios) {
          await page.goto(route);
          await page.locator(selector).first().waitFor({ timeout: 10000 });
          if (route.startsWith("/decision?inspect=")) {
            const database = route.includes("=database");
            await page
              .getByLabel("Saved decision JSON")
              .setInputFiles(
                database
                  ? "evaluation/v12.6/postgres.json"
                  : "evaluation/v12.4/review.json",
              );
            if (database) {
              await page
                .getByText("Saved database trials", { exact: true })
                .first()
                .waitFor();
            } else {
              await page
                .getByLabel("Comparison JSON")
                .setInputFiles("evaluation/v12.6/omitted.json");
              await page
                .getByText("Evidence changes", { exact: true })
                .first()
                .waitFor();
            }
          }
          if (
            route === "/regression#repair" ||
            route === "/regression#rebate-repair"
          ) {
            await page
              .locator("main details:not([data-strength]) summary")
              .first()
              .click();
            await page.locator("main [data-strength] summary").click();
            await page
              .getByRole("table", { name: "Recorded mutation results" })
              .waitFor();
          }
          if (route === "/decision#database") {
            await page.getByText("Run 12 trials").click();
            await page
              .getByText("12 / 12 trials verified")
              .first()
              .waitFor({ timeout: 20000 });
            await page.locator(".rfdb-method summary").click();
          }
          if (route === "/decision#change") {
            await page.getByText("See the source changes").click();
          }
          if (route === "/decision#review") {
            await page
              .getByLabel("Saved decision JSON")
              .setInputFiles("evaluation/v12.4/review.json");
            await page.getByText("Restore review").waitFor();
          }
          if (route === "/decision#repair") {
            await page.getByText("Run three controls").click();
            await page
              .getByText("Download decision")
              .waitFor({ timeout: 10000 });
          }
          if (route === "/start?preview=directory") {
            if (width < 1151) await page.locator(".siteToggle").click();
            await page.locator(".directoryTrigger").click();
            await page.locator(".workspaceDirectory[open]").waitFor();
          }
          if (route === "/start?preview=feedback") {
            await page.locator(".ev-options > button").last().click();
            await page.locator(".ev-feedback").waitFor();
          }
          if (route.startsWith("/investigate#")) {
            if (route === "/investigate#case") {
              await page.getByText("Run comparison").click();
              await page.getByText("Pause").click();
              await page
                .getByRole("button", { name: "Ask", exact: true })
                .click();
              await page.locator(".ix-answer").waitFor();
            }
            await page
              .locator("main details")
              .evaluateAll((items) =>
                items.forEach((node) => (node.open = true)),
              );
          }
          if (route === "/incident#dossier") {
            await page.getByText("Preview handoff", { exact: true }).click();
            await page.locator(".ir pre").waitFor();
          }
          await page.evaluate(() => document.fonts.ready);
          if ((await page.locator("html").getAttribute("data-theme")) !== theme)
            throw Error("Theme mismatch on " + route);
          await page.addScriptTag({
            path: require.resolve("axe-core/axe.min.js"),
          });
          const { violations, incomplete } = await page.evaluate(() =>
            window.axe.run({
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
            }),
          );
          // A label on a generic container can disappear in accessibility trees.
          // Treat unresolved role/attribute mismatches as blocking, too.
          const issues = [
            ...violations,
            ...incomplete.filter((v) => v.id === "aria-prohibited-attr"),
          ].map((v) => ({
            id: v.id,
            nodes: v.nodes.map((n) => [n.target, n.failureSummary]),
          }));
          console.log(
            theme,
            width,
            route,
            issues.map((i) => i.id).join(",") || "pass",
          );
          results.push({
            theme,
            width,
            route,
            issues,
            incomplete: incomplete.map((i) => i.id),
          });
        }
        await page.close();
      }
    mkdirSync(".local", { recursive: true });
    writeFileSync(
      ".local/accessibility.json",
      JSON.stringify(results, null, 2),
    );
    if (results.some((r) => r.issues.length)) process.exitCode = 1;
  } finally {
    await browser.close();
  }
  // Keep native keyboard navigation in CI without altering archived view counts.
  await require("./native_review.cjs").checkNativeReview();
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
