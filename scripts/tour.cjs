// Record only the production app, with API calls redirected to the restored scratch database.
const { chromium } = require("playwright");
const { mkdirSync, writeFileSync } = require("node:fs");
const origin = "http://127.0.0.1:3010";
const scratch = "http://127.0.0.1:8120";
const speed = process.env.RI_PREVIEW ? 0.075 : 1;
const title =
  '<html lang="en"><head><meta charset="utf-8"><style>*{box-sizing:border-box}body{margin:0;background:#12283b;color:#fcffff;font:18px -apple-system,BlinkMacSystemFont,sans-serif}iframe{width:100%;border:0;display:block;height:786px;background:#f6f8fa}aside{display:flex;align-items:center;gap:32px;padding:0 75px;height:109px}strong{font-size:14px;color:#64e8d4;letter-spacing:2px;font-weight:680;min-width:186px}p{font-size:23px;font-weight:490;line-height:1.38;max-width:1030px;margin:0}#progress{height:5px;background:#47d6ba;transition:width .35s}#cover{position:absolute;inset:0;background:radial-gradient(ellipse at 85% 0,#12555c,transparent 60%),#102739;display:flex;justify-content:center;flex-direction:column;padding:120px;transition:opacity .5s;pointer-events:none}#cover div{font-size:19px;letter-spacing:4px;color:#65dfc9;font-weight:600;text-transform:uppercase}h1{font-size:77px;letter-spacing:-3px;line-height:1.1;margin:36px 0}#cover span{font-size:29px;color:#c5d8e5;line-height:1.45}hr{background:#42d3b4;border:0;width:120px;height:6px;margin:0 0 40px}#cover small{position:absolute;bottom:70px;font-size:18px;color:#9bb4c6}</style></head><body><iframe src="/"></iframe><div id="progress"></div><aside><strong></strong><p></p></aside><div id="cover"><hr><div>Release Intelligence</div><h1>All nine tests passed.<br>Would you release?</h1><span>A settlement retry, a missing test and a second debit.</span><small>NORTHSTAR &nbsp; / &nbsp; FICTIONAL ACCOUNT &nbsp; / &nbsp; LOCAL DEMO</small></div></body></html>';
(async () => {
  const b = await chromium.launch();
  mkdirSync(".local/tour", { recursive: true });
  const size = { width: 1440, height: 900 };
  const ctx = await b.newContext({
    viewport: size,
    recordVideo: { dir: ".local/tour", size },
  });
  await ctx.route("**/api/**", async (route) => {
    const u = new URL(route.request().url());
    const url = scratch + u.pathname.slice(4) + u.search;
    const res = await route.fetch({ url, maxRedirects: 0 });
    await route.fulfill({ response: res });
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
        document.querySelector("#progress").style.width = (n / 16) * 100 + "%";
        document.querySelector("#cover").style.opacity = "0";
      },
      { n, label, caption },
    );
    await pause(500);
    if ([1, 3, 7, 11, 13, 15].includes(n))
      await page.screenshot({ path: ".local/tour/scene" + n + ".png" });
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
    await position(".title", 24);
    await pause(4400);
    await beat(
      1,
      "THE QUESTION",
      "CI is green. Three of the four affected requirements have direct evidence. One critical behavior is still untested.",
      7300,
    );
    await f.getByRole("button", { name: "Code changes" }).click();
    await position("nav");
    await beat(
      2,
      "THE CHANGE",
      "The provider key now includes an attempt number. After a lost confirmation, the next request could look like a new debit.",
      8000,
    );
    await f.getByRole("button", { name: "Impact map" }).click();
    await position(".impact", 14);
    await beat(
      3,
      "THE GAP",
      "Four passing tests call the settlement endpoint. Three reach the changed line. None retries a payment after a timeout.",
      8400,
    );
    await f.locator(".path").getByText("test_completed_replay").click();
    await beat(
      4,
      "THE DISTINCTION",
      "The existing replay test gets two successful responses. The second call exits before line 13. It never loses a confirmation.",
      8500,
    );
    await f.getByRole("button", { name: "Close" }).click();
    await f.locator(".path").getByText("confirm settlement").click();
    await f.getByRole("button", { name: "settlement.png" }).click();
    await f.getByText(/SHA-256 verified/).waitFor();
    await position(".library");
    await beat(
      5,
      "THE EVIDENCE",
      "The original screenshot shows $975 after one $25 payment. The browser checks the stored file’s SHA-256 before showing it.",
      7800,
    );
    await f.getByRole("button", { name: "Overview" }).click();
    await position(".risks");
    await f.getByText("AI test recommendation").waitFor();
    await beat(
      6,
      "LOCAL AI",
      "Qwen selected a timeout test from four choices. The validator checked the requirement, changed line and scenario before showing it.",
      8100,
    );
    await f.getByText("View retry experiment").click();
    await f.getByText("Likely · Product defect").waitFor();
    await position("nav");
    await beat(
      7,
      "THE EXPERIMENT",
      "A separate diagnostic runs that missing test. It expected $975 and found $950. The original green run is preserved.",
      8500,
    );
    await f.getByText("test_timeout_retry").click();
    await beat(
      8,
      "THE SIGNAL",
      "The same payment received a 504 followed by a 200. Both attempts executed the key assignment. A product defect is the leading explanation.",
      9000,
    );
    await f.getByRole("button", { name: "Close" }).click();
    await f.getByText(/Return to candidate/).click();
    await f.getByText("Record decision").click();
    await f.getByRole("button", { name: "Hold", exact: true }).click();
    await f.getByLabel("Reviewer").fill("Demo QA lead");
    await f
      .getByLabel("Rationale")
      .fill(
        "Hold PR #184. The timeout experiment produced a second $25 debit. Require a stable payment key and a passing SET-104 regression before release.",
      );
    await beat(
      9,
      "HUMAN REVIEW",
      "A reviewer records a hold and explains the release condition. The model has no approval or deployment permission.",
      7100,
    );
    await f.getByText("Save decision").click();
    await f
      .getByText(/Hold · Demo QA lead/)
      .first()
      .waitFor();
    await position(".title");
    await beat(
      10,
      "AUDIT TRAIL",
      "The decision stays tied to its run, open findings, policy and evidence manifest. This walkthrough uses a disposable database copy.",
      7900,
    );
    await f.getByLabel("Project", { exact: true }).selectOption("parcel");
    await f.getByText("Ready", { exact: true }).waitFor();
    await position(".title");
    await beat(
      11,
      "SECOND PROJECT",
      "A second project imports a pricing change. Tests at 500 and 501 grams cover both sides of the shipping threshold.",
      6800,
    );
    await f.getByText("Evaluation", { exact: true }).click();
    await f.locator(".scores").waitFor();
    await beat(
      12,
      "EVALUATION",
      "On 28 authored cases the rules caught all labeled risks. The failure investigator identified seven of nine expected categories.",
      8100,
    );
    await position(".evaluation .detail");
    await beat(
      13,
      "MODEL CHECK",
      "Qwen Coder passed validation on six of eight recommendations. Qwen passed twice. Unsupported selections were withheld.",
      7900,
    );
    await position(".evaluation > section:nth-of-type(2)");
    await beat(
      14,
      "TRADEOFFS",
      "On 30 executable variants, the rules flagged 14 of 15 defective candidates. Ten safe candidates also needed review. AI and rules tied.",
      8700,
    );
    await f.getByLabel("Case filter").selectOption("Classification misses");
    await f.locator(".cases summary").first().click();
    await position(".cases");
    await beat(
      15,
      "LIMITATIONS",
      "The investigator reports uncertainty when the evidence is ambiguous. Inspect the disagreement and export the full dataset to reproduce it.",
      7500,
    );
    await f.getByText("Dashboard", { exact: true }).click();
    await f.locator(".amber").waitFor();
    await position(".title");
    await beat(
      16,
      "THE DECISION",
      "A green build alone was not enough. The team can now explain exactly what failed and what has to change before release.",
      7100,
    );
    await page.evaluate(() => {
      const c = document.querySelector("#cover");
      c.querySelector("h1").innerHTML =
        "Know what changed.<br>Know what was tested.<br>Know what risk remains.";
      c.querySelector("span").textContent =
        "Evidence first. The decision stays with a person.";
      c.style.opacity = "1";
    });
    await pause(4400);
    writeFileSync(".local/tour/chapters.json", JSON.stringify(chapters));
  } catch (e) {
    await page.screenshot({ path: ".local/tour/error.png" });
    throw e;
  } finally {
    await ctx.close();
    await b.close();
  }
  require("node:fs").copyFileSync(
    recording,
    ".local/tour/" + (speed === 1 ? "walkthrough" : "preview") + ".webm",
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
