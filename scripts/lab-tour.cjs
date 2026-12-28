// Capture real, local practice interactions. No cloud or reviewer database calls.
const { chromium } = require("playwright");
const { mkdirSync, writeFileSync } = require("node:fs");
const path = require("node:path");
const base = `http://127.0.0.1:${process.env.RI_WEB_PORT || 3000}`;
const preview = process.env.RI_PREVIEW === "1";
const folder = preview ? ".local/lab-preview" : ".local/lab-tour";
const size = { width: 1440, height: 900 };
const frame = `<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;font:18px -apple-system,BlinkMacSystemFont,sans-serif;background:#10293a;color:#fff}
iframe{display:block;border:0;width:100%;height:778px;background:#f6f8fa}
#meter{height:5px;background:#72edca;transition:width .45s}
footer{height:117px;padding:0 80px;display:grid;grid-template-columns:245px 1fr;align-items:center;gap:25px}
footer b,aside strong{font-size:15px;font-weight:680;letter-spacing:2px;color:#82ecd0;text-transform:uppercase}
p{line-height:1.42;font-size:24px;margin:0;font-weight:490;letter-spacing:-.2px}
aside{position:absolute;inset:0;background:radial-gradient(ellipse at 90% 22%,#135764,transparent 65%),#102639;display:grid;align-content:center;padding:120px;pointer-events:none;transition:opacity .55s}
aside strong{font-size:21px;letter-spacing:3px}
aside i{display:block;width:114px;height:6px;background:#7cddce;margin-bottom:48px}
h1{font-size:89px;letter-spacing:-3.6px;line-height:1.04;margin:36px 0;font-weight:660}
aside div{font-size:30px;color:#c5dce8}small{position:absolute;bottom:68px;left:120px;font-size:16px;color:#a4bece;letter-spacing:2px}
</style></head><body><iframe src="/lab"></iframe><div id="meter"></div><footer><b></b><p></p></footer><aside><i></i><strong>Release Intelligence</strong><h1>One recorded debit.<br>Where did $25 go?</h1><div>A release decision under conflicting evidence.</div><small>NORTHSTAR &nbsp; / &nbsp; SYNTHETIC TRANSFERS &nbsp; / &nbsp; LOCAL EXPERIMENT</small></aside></body></html>`;
(async () => {
  mkdirSync(folder, { recursive: true });
  const b = await chromium.launch();
  const ctx = await b.newContext({
    viewport: size,
    ...(preview ? {} : { recordVideo: { dir: folder, size } }),
  });
  await ctx.route("**/*", (r) => {
    const target = new URL(r.request().url());
    if (target.origin !== base) return r.abort();
    if (target.pathname === "/lab-tour")
      return r.fulfill({
        contentType: "text/html; charset=utf-8",
        body: frame,
      });
    if (
      target.pathname.startsWith("/api/") &&
      !target.pathname.startsWith("/api/lab/")
    )
      return r.abort();
    return r.continue();
  });
  const page = await ctx.newPage();
  page.setDefaultTimeout(6500);
  const chapters = [];
  const start = Date.now();
  let f;
  async function pause(n) {
    await page.waitForTimeout(preview ? 100 : n);
  }
  async function focus(css, index = 0, margin = 35) {
    const target = f.locator(css).nth(index);
    await target.waitFor();
    await target.evaluate(
      (el, options) =>
        window.scrollTo({
          top: el.getBoundingClientRect().top + scrollY - options.margin,
          behavior: options.behavior,
        }),
      { margin, behavior: preview ? "instant" : "smooth" },
    );
    await pause(570);
  }
  async function scene(label, caption, duration = 8300) {
    const n = chapters.length + 1;
    chapters.push({
      time: Math.round((Date.now() - start) / 1000),
      label,
      caption,
    });
    await page.evaluate(
      ({ n, label, caption }) => {
        document.querySelector("aside").style.opacity = "0";
        document.querySelector("footer b").textContent =
          String(n).padStart(2, "0") + "　" + label;
        document.querySelector("footer p").textContent = caption;
        document.getElementById("meter").style.width = (n / 19) * 100 + "%";
      },
      { n, label, caption },
    );
    console.log(n, label);
    await pause(610);
    if (preview || [1, 6, 10, 19].includes(n))
      await page.screenshot({ path: path.join(folder, "scene" + n + ".png") });
    await pause(duration - 610);
  }
  async function go(hash, selector) {
    await f.evaluate((hash) => {
      location.hash = hash;
    }, hash);
    await f.locator(selector).first().waitFor();
    await pause(240);
  }
  const button = (name) => f.getByRole("button", { name }).click();
  try {
    await page.goto(base + "/lab-tour");
    f = page.frames().find((fr) => fr.parentFrame());
    await f.locator(".rl-cover").waitFor();
    await f.evaluate(() => document.fonts.ready);
    await pause(4700);
    await scene(
      "The question",
      "A $25 payment should leave $975. The bank reports one debit and a successful receipt, but the customer has only $950.",
    );
    await focus(".rl-guide");
    await scene(
      "The green build",
      "Start with the original change. All nine checks passed. Three reached the changed code. None retried a payment after losing confirmation.",
    );
    await button("Challenge the repair");
    await scene(
      "A partial repair",
      "Reusing the payment key prevents the second debit. The $25 test now passes. Would you accept this fix?",
    );
    await button("$500.01");
    await scene(
      "The boundary",
      "At $500.01 the stable key still fails. The service checks the remaining balance too early. The complete repair reconciles the previous debit first.",
    );
    await go("review/8/study", ".rl-code");
    await focus(".rl-view");
    await scene(
      "Another change",
      "Now test a harder variant. Two settings changed. Should we replay a completed payment or lose two confirmations on the same payment?",
    );
    await button("Seal and compare");
    await f.locator(".rl-option").first().waitFor();
    await scene(
      "Anonymous review",
      "The answers are sealed. Equivalent choices appear together. Read the cited lines and choose before seeing which model proposed each test.",
    );
    await button(/Two lost responses/);
    await f.getByText("A test exposed the defect").waitFor();
    await focus(".rl-split");
    await scene(
      "Disagreement",
      "The smaller Qwen model picked the revealing test. The larger model and the rules both picked a completed replay. Their agreement missed the fault.",
    );
    await focus(".rl-view section", 1);
    await scene(
      "The witness",
      "Two timeouts followed by success leave the wrong balance. The replay with two successful responses passes. The event order matters.",
    );
    await f.getByText("Run counterexample").click();
    await f.locator(".rl-attempt").first().waitFor();
    await f.getByLabel("Assert the final balance").uncheck();
    await button("Run three versions");
    await f.getByText("Evidence is incomplete").waitFor();
    await focus(".rl-split");
    await scene(
      "Weak evidence",
      "Turn off the balance assertion. Every remaining check passes, including the number of debits. The lab still refuses to call the evidence complete.",
    );
    await f.getByLabel("Assert the final balance").check();
    await button("Run three versions");
    await f.getByText("Keep this regression").waitFor();
    await focus(".rl-split");
    await scene(
      "Reproduction",
      "Restore the assertion and run three fresh accounts. The candidate fails. The repair passes. Reintroducing the fault breaks the test again.",
    );
    await f.getByLabel("Test language").selectOption("REST Assured");
    await focus(".rl-view section", 2);
    await scene(
      "Regression",
      "A reviewed template produces Java REST Assured, Playwright or pytest source. Only the restricted payment scenario runs automatically.",
    );
    await go("review/16/pilot", ".rl-code");
    await button("Seal and compare");
    await button(/Insufficient funds/);
    await f.getByText("A test exposed the defect").waitFor();
    await focus(".rl-split");
    await scene(
      "A second case",
      "In an earlier four-case pilot the larger model spotted an overdraft risk the rules missed. Its prompt was different. Keep the two experiments separate.",
    );
    await go("study", ".rl-bars");
    await focus(".rl-view section");
    await scene(
      "The benchmark",
      "Rules earned 9 discoveries. Each model earned 3. The 27B picks exposed 4 faults, but case 14 failed the citation check.",
    );
    await go("reliability", ".rl-view details");
    await f.getByText(/Delayed and duplicate delivery/).click();
    await focus(".rl-view section");
    await scene(
      "Crash recovery",
      "A real worker exits after a committed debit. PostgreSQL retains the posting. A fresh worker reconciles it, and delayed events cannot undo settlement.",
    );
    await focus(".rl-view section", 2);
    await scene(
      "Test the tests",
      "Six Python faults were exposed by generated scenarios. Nine Java receipt mutations were also detected. These results cover the selected behaviors only.",
    );
    await go("policy", ".rl-options");
    await f.getByText("Try freshness alone").click();
    await f.getByText("2 decisions changed").waitFor();
    await focus(".rl-view section");
    await scene(
      "Trade-offs",
      "A 24-hour freshness rule adds two unnecessary holds and misses the same three defects. These decisions are simulated on identical evidence.",
    );
    await button("Run simulation");
    await f.getByText("Simulated traffic · Just executed").waitFor();
    await focus(".rl-view section", 1);
    await scene(
      "After rollout",
      "The simulated rollout exposes the missed balance mismatch. A successful HTTP receipt cannot establish that the money moved correctly.",
    );
    await go("replay/8", ".rl-attempt");
    await button("Run three versions");
    await f.getByText("Human review · Create a practice receipt").click();
    await f.getByLabel("Fictional reviewer").fill("Demo QA lead");
    await f
      .getByLabel("Decision rationale")
      .fill(
        "Hold the candidate. The account lost $50 for one $25 payment. Keep the repeated-timeout regression before accepting the repair.",
      );
    await focus(".rl-view section", 1);
    await scene(
      "Human decision",
      "The reviewer chooses a hold and records the financial impact. A fresh replay must match the evidence before a practice receipt can be issued.",
    );
    await button("Verify and create receipt");
    await f.getByText("Hold candidate · Demo QA lead").waitFor();
    await focus(".rl-view section", 1);
    await scene(
      "The record",
      "The receipt includes the reviewer, rationale and exact test evidence. No deployment takes place. A person owns the release decision.",
      6700,
    );
    await page.evaluate(() => {
      const cover = document.querySelector("aside");
      cover.querySelector("h1").innerHTML =
        "Know what changed.<br>Know what risk remains.";
      cover.querySelector("div").textContent =
        "Every recommendation should survive a test.";
      cover.style.opacity = 1;
    });
    await pause(4200);
    writeFileSync(
      path.join(folder, "chapters.json"),
      JSON.stringify(chapters, null, 2),
    );
    await ctx.close();
    if (!preview)
      await page.video().saveAs(path.join(folder, "walkthrough.webm"));
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
