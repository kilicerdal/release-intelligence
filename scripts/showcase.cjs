// Record only the production app, on a disposable local database with fictional reviewers.
const { chromium } = require("playwright");
const { mkdirSync, writeFileSync } = require("node:fs");
const origin = "http://127.0.0.1:3000";

if (process.env.RI_TEST_PRACTICE !== "1")
  throw Error("Use only on an isolated practice database.");
const speed = process.env.RI_PREVIEW ? 0.075 : 1;
const title =
  '<html lang="en"><head><meta charset="utf-8"><style>*{box-sizing:border-box}body{margin:0;background:#12283b;color:#fcffff;font:18px -apple-system,BlinkMacSystemFont,sans-serif}iframe{width:100%;border:0;display:block;height:786px;background:#f6f8fa}aside{display:flex;align-items:center;gap:32px;padding:0 75px;height:109px}strong{font-size:14px;color:#64e8d4;letter-spacing:2px;font-weight:680;min-width:186px}p{font-size:23px;font-weight:490;line-height:1.38;max-width:1030px;margin:0}#progress{height:5px;background:#47d6ba;transition:width .35s}#cover{position:absolute;inset:0;background:radial-gradient(ellipse at 85% 0,#12555c,transparent 60%),#102739;display:flex;justify-content:center;flex-direction:column;padding:120px;transition:opacity .5s;pointer-events:none}#cover div{font-size:19px;letter-spacing:4px;color:#65dfc9;font-weight:600;text-transform:uppercase}h1{font-size:77px;letter-spacing:-3px;line-height:1.1;margin:36px 0}#cover span{font-size:29px;color:#c5d8e5;line-height:1.45}hr{background:#42d3b4;border:0;width:120px;height:6px;margin:0 0 40px}#cover small{position:absolute;bottom:70px;font-size:18px;color:#9bb4c6}</style></head><body><iframe src="/"></iframe><div id="progress"></div><aside><strong></strong><p></p></aside><div id="cover"><hr><div>Release Intelligence · 2.0</div><h1>The build is green.<br>Is the money safe?</h1><span>Two different failures. Three revisions. One human decision.</span><small>NORTHSTAR &nbsp; / &nbsp; FICTIONAL ACCOUNT &nbsp; / &nbsp; LOCAL DEMO</small></div></body></html>';
(async () => {
  const b = await chromium.launch();
  mkdirSync(".local/v2-tour", { recursive: true });
  const size = { width: 1440, height: 900 };
  const ctx = await b.newContext({
    viewport: size,
    recordVideo: { dir: ".local/v2-tour", size },
  });
  await ctx.route(origin + "/tour", (route) =>
    route.fulfill({ contentType: "text/html; charset=utf-8", body: title }),
  );
  const page = await ctx.newPage();
  const recording = await page.video().path();
  page.setDefaultTimeout(8000);
  const pause = async (ms) => page.waitForTimeout(Math.round(ms * speed));
  let f;
  const chapters = [];
  const start = Date.now();
  const beat = async (n, label, caption, ms = 6100) => {
    console.log(n, label, caption);
    chapters.push({
      time: Math.round((Date.now() - start) / 1000),
      label,
      caption,
    });
    await page.evaluate(
      ({ n, label, caption }) => {
        document.querySelector("strong").textContent =
          String(n).padStart(2, "0") + "　" + label;
        document.querySelector("p").textContent = caption;
        document.querySelector("#progress").style.width = (n / 12) * 100 + "%";
        document.querySelector("#cover").style.opacity = "0";
      },
      { n, label, caption },
    );
    await pause(500);
    if ([1, 3, 4, 7, 8, 9, 11, 12].includes(n))
      await page.screenshot({ path: ".local/v2-tour/scene" + n + ".png" });
    await pause(ms - 500);
  };
  const position = async (selector, margin = 20) => {
    await f.locator(selector).first().waitFor({ state: "visible" });
    await f.evaluate(
      ([selector, margin]) => {
        window.scrollTo({
          top:
            document.querySelector(selector).getBoundingClientRect().top +
            window.scrollY -
            margin,
          behavior: "smooth",
        });
      },
      [selector, margin],
    );
    await page.waitForTimeout(speed === 1 ? 500 : 150);
  };
  try {
    await page.goto(origin + "/tour");
    f = page.frames().find((x) => x.parentFrame());
    await f.locator(".amber").waitFor();
    await f.evaluate(() => document.fonts.ready);
    await position(".title", 22);
    await pause(3400);
    await beat(
      1,
      "The gap",
      "All nine checks passed. Three reached the changed line, yet none retried a payment after its confirmation was lost.",
    );
    await f.getByText("View retry experiment").click();
    await f.locator(".failureBanner").waitFor();
    await position(".failureBanner");
    await beat(
      2,
      "Reproduce",
      "A separate test commits a $25 debit, loses the confirmation and retries. The customer has $950 instead of $975.",
    );
    await f.getByText("Compare three versions").click();
    await f.locator(".proofMatrix").waitFor();
    await position(".labHero");
    await beat(
      3,
      "One payment",
      "The original version treats each attempt as a fresh debit. Restoring the stable payment key fixes this $25 case.",
    );
    await f.locator('[href="#compare/high_50001"]').click();
    await f.getByText("The money moved. The payment stayed open.").waitFor();
    await position(".labHero");
    await beat(
      4,
      "The boundary",
      "At $500.01, even the old key fails. The retry checks the remaining balance before recognizing the first debit.",
    );
    await f.locator('[href="#compare/high_100000"]').click();
    await f
      .locator(".proofPanel")
      .getByText(/High-value retry.*1,000/)
      .waitFor();
    await beat(
      5,
      "Reconcile",
      "The repair checks the payment identity first. Even at the full balance it confirms the payment with one debit.",
    );
    await f.getByRole("link", { name: "Impact", exact: true }).click();
    await f.locator(".pathLab").first().waitFor();
    await f.locator(".pathLab summary").first().click();
    await position(".labTabs");
    await beat(
      6,
      "Trace impact",
      "A shared validator touches payment creation and settlement. Overlapping paths count each requirement once.",
    );
    await f.getByText("Test planner").click();
    await f
      .getByLabel("Change to investigate")
      .selectOption({ label: "inclusive balance boundary" });
    await f
      .locator(".statLine")
      .filter({ hasText: "Exact balance" })
      .getByText(/Selected/)
      .waitFor();
    await position(".labTabs");
    await beat(
      7,
      "Choose a test",
      "With one slot, an inclusive balance change points to the exact-balance check. Other critical risks stay visible.",
    );
    await f.getByText("AI study").click();
    await f.locator(".meterLab").first().waitFor();
    await position(".labHero");
    await beat(
      8,
      "Measure AI",
      "On 20 synthetic changes, adding local Qwen to the rules found no additional defects. The model cannot approve a release.",
    );
    await f.getByText("Review queue", { exact: true }).click();
    await f.getByText("New practice PR").click();
    await f.getByText("Practice review · original").waitFor();
    const review = f.url();
    const number = (await f.locator(".labBox small").first().innerText()).match(
      /#(\d+)/,
    )[1];
    await f.getByText("Review and decide").click();
    await f.getByText("Record decision").click();
    await f.getByText("Hold", { exact: true }).click();
    await f.getByLabel("Reviewer", { exact: true }).fill("Demo reviewer");
    await f.getByLabel("Rationale").fill("A timeout can cause a second debit.");
    await f.getByLabel("Follow-up owner").fill("Payments");
    await f.getByLabel("Target date").fill("2027-01-15");
    await f
      .getByLabel("Requested proof")
      .fill("Check the debit count, balance and final state after retry.");
    await beat(
      9,
      "Human review",
      "In a practice PR the reviewer places a hold on SET-104 and specifies the evidence needed to revisit it.",
    );
    await f.getByText("Save decision").click();
    await f.getByRole("dialog").waitFor({ state: "hidden" });
    await f.goto(review);
    await f.getByText("Run partial repair").click();
    await f.getByText("Practice review · stable").waitFor();
    await position(".practice");
    await beat(
      10,
      "Partial repair",
      "Three cases still fail. The previous hold remains visible and this revision has no approval.",
    );
    await f.getByText("Run complete repair").click();
    await f.getByText("Practice review · repaired").waitFor();
    await f.getByRole("searchbox").fill(number);
    await position(".queueBox", 8);
    await beat(
      11,
      "New evidence",
      "All ten checks pass on the corrected revision. The system records SET-104 as resolved and waits for a fresh decision.",
    );
    await f.getByText("Review and decide").click();
    await f.getByText("Record decision").click();
    await f.getByText("Approve", { exact: true }).click();
    await f.getByLabel("Reviewer", { exact: true }).fill("Demo reviewer");
    await f
      .getByLabel("Rationale")
      .fill(
        "Verified a single debit and correct final state at every tested boundary.",
      );
    await f.getByText("Save decision").click();
    await f.getByRole("dialog").waitFor({ state: "hidden" });
    await position(".title");
    await beat(
      12,
      "Decision log",
      "A person approves this specific practice revision. The evidence, rationale and history remain available. Nothing deploys.",
      7600,
    );
    writeFileSync(
      ".local/v2-tour/chapters.json",
      JSON.stringify(chapters, null, 2),
    );
  } finally {
    await ctx.close();
    await b.close();
  }
  require("node:fs").copyFileSync(
    recording,
    ".local/v2-tour/" + (speed === 1 ? "walkthrough" : "preview") + ".webm",
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
