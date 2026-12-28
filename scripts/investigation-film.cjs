/* Capture the historical v10 investigation from an already running local preview. */
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const { mkdirSync, readFileSync, writeFileSync } = require("node:fs");
const { chromium } = require("playwright");
const root = ".local/investigation-film";
const output = "showcase/Release-Intelligence-v10";
const port = Number(process.env.RI_WEB_PORT || 3000);
const origin = new URL("http://127.0.0.1:" + port).origin;
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const seconds = 8,
  fps = 24;
const stamp = (n) => new Date(n * seconds * 1000).toISOString().slice(14, 19);
const pad = (n) => String(n).padStart(2, "0");
const scenes = [
  [
    "Live comparison",
    "One payment. Two refunds.",
    "A customer paid $100. Two requests arrive for $60 and $50. Which credits should the system accept?",
    "Run refund case 0 and pause on Inputs.",
    "input",
  ],
  [
    "Candidate",
    "The extra $10",
    "The candidate checks each request against the original payment. Both pass, and the customer gets $110 back.",
    "Select Candidate. The expected list contains only $60.",
    "candidate",
  ],
  [
    "Repair",
    "Check what remains.",
    "The first credit leaves $40. The repair rejects the $50 request. Compare the actual credits with the expected list.",
    "Select Repair. Both lists now show a single $60 credit.",
    "repair",
  ],
  [
    "Git history",
    "Both branches passed.",
    "The wallet and portal each pass their own checks. In the test repository, merging them pays out $110 against a $100 limit.",
    "Open Git history with both channels enabled. The combined $110 blocks the release.",
    "merge",
  ],
  [
    "Rollout order",
    "Install the limit first.",
    "The guard checks the shared balance before either channel can overpay. In this order, every rollout step stays within budget.",
    "Enable the shared refund limit and place the guard first. Each step uses a fresh order.",
    "order",
  ],
  [
    "Test quality",
    "12 rows. Only 9 tests.",
    "One worker sent its results twice. Another worker’s tests are missing. Counting distinct test IDs exposes the gap.",
    "Select Duplicate delivery. The inventory flags the missing catalog and repeated loans results.",
    "tests",
  ],
  [
    "Recovery",
    "Whose cent is it?",
    "A migration moves one cent between customers. The total still balances. Comparing each record catches two changed rows.",
    "Select Move one cent between customers in the recorded PostgreSQL rehearsal.",
    "systems",
  ],
  [
    "AI review",
    "Eight approvals slipped through.",
    "Across 288 recorded local replies, a guard caught 44 of 52 unsafe approvals. The same receipts appeared under several conditions.",
    "Open the paired study and choose receipt T46033.",
    "models",
  ],
  [
    "Receipt T46033",
    "159 cents should be 160.",
    "Qwen3.5 27B repeated the observed amount. Both the model and the guard approved a payment that was one cent short.",
    "Read the full evidence result for T46033. The target is HOLD. The model and guard both say PASS.",
    "receipt",
  ],
  [
    "Local import",
    "Late on the due date?",
    "The library example marks a book late on the day it’s due. Import the local results and map the loan tests to catch the error.",
    "Load the local JSON file, map Loan.java to LOAN-14 and include every reported check.",
    "defect",
  ],
  [
    "Handoff",
    "Keep the evidence.",
    "The repaired revision passes the mapped tests. Export the report and replay the checks before trusting the imported results.",
    "Select the repaired revision, repeat the mapping and download the HTML report. The import does not verify who ran the tests.",
    "fixed",
  ],
];
async function capture(page, action) {
  const main = page.locator("main.ix");
  const btn = (name) => main.getByRole("button", { name, exact: true }).click();
  const tab = async (id) => {
    await main.locator('.ix-tabs a[href="#' + id + '"]').click();
    await page.locator('main[data-investigation="' + id + '"]').waitFor();
  };
  const panels = main.locator("section");
  const matching = (title) => panels.filter({ hasText: title }).first();
  let target = main.locator(".ix-dark"),
    expected,
    focus = ".ix-stage";
  switch (action) {
    case "input":
      await btn("Run comparison");
      await btn("Pause");
      await btn("1 · Inputs");
      expected = "Executed locally";
      break;
    case "candidate":
      await btn("2 · Candidate");
      expected = "$60.00 + $50.00";
      break;
    case "repair":
      await btn("4 · Repair");
      expected = "Back to input";
      break;
    case "merge":
      await tab("history");
      target = matching("Two green branches");
      expected = "$110.00 credited · BLOCK";
      focus = ".ix-result";
      break;
    case "order":
      await main.getByLabel("Enforce shared refund limit").check();
      await main.getByLabel("Rollout order").selectOption("5");
      target = matching("Deployment sequence");
      expected = "Peak excess · $0.00";
      focus = "select";
      break;
    case "tests":
      await tab("tests");
      await main.getByLabel("Execution evidence").selectOption("2");
      target = matching("Parallel builds");
      expected = "9 unique of 12 expected";
      focus = ".ix-result";
      break;
    case "systems":
      await tab("systems");
      await main.getByLabel("Migration").selectOption("3");
      target = matching("Migration rehearsal");
      expected = "BLOCK · 2 of 4 rows changed";
      focus = ".ix-result";
      break;
    case "models":
      await tab("models");
      await page.setViewportSize({ width: 742, height: 1500 });
      await main.getByLabel("Compare the same receipt").selectOption("26");
      target = panels.first();
      expected = "44 of 52";
      focus = "select";
      break;
    case "receipt":
      await page.setViewportSize({ width: 1160, height: 1500 });
      target = main.locator(".ix-grid section").last().locator(".ix-result");
      expected = "Expected 160 · Observed 159 · Model 159";
      focus = "span:last-of-type";
      break;
    case "defect":
    case "fixed": {
      if (action === "fixed") await tab("case");
      await tab("project");
      await page.setViewportSize({ width: 590, height: 1500 });
      const input = main.getByLabel("Open project JSON");
      await input.setInputFiles("evaluation/v10/library.json");
      await main.getByText(/Private snapshot/i).waitFor();
      if (action === "fixed")
        await main.getByLabel("Head revision").selectOption("2");
      await btn("Map a requirement");
      await main.getByLabel("Requirement ID").fill("LOAN-14");
      await main.getByLabel("Requirement title").fill("Return on the due date");
      await main.getByLabel(/Loan.java/).check();
      await btn("Select all checks");
      await btn("Review evidence");
      expected = action === "fixed" ? "MAPPED CHECKS PASSED" : "BLOCK";
      await main
        .getByRole("heading", { name: expected, exact: true })
        .waitFor();
      target = matching("Execution identity");
      focus = ".ix-line";
      if (action === "fixed") {
        const file = page.waitForEvent("download");
        await btn("Download report");
        assert.equal((await file).suggestedFilename(), "investigation.html");
      }
      break;
    }
    default:
      throw Error(action);
  }
  await page.mouse.move(1, 1);
  await page.evaluate(async () => {
    await document.fonts.ready;
    document.activeElement.blur();
  });
  await target.waitFor();
  const text = await target.innerText();
  console.log("Captured", action);
  assert.ok(text.includes(expected), action);
  if (action === "repair") assert.ok(!text.includes("$50.00"));
  if (action === "receipt") assert.ok(text.includes("Model PASS → Guard PASS"));
  if (action === "defect") assert.match(text, /dueDayIsInclusive\s+failure/);
  assert.ok(await target.evaluate((el) => el.scrollWidth <= el.clientWidth));
  const box = await target.boundingBox(),
    area = await target.locator(focus).first().boundingBox();
  const image = await target.screenshot({ animations: "disabled" });
  return { image, box, area };
}
function encode() {
  const result = spawnSync(
    ".venv/bin/python",
    ["-c", "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"],
    { encoding: "utf8" },
  );
  assert.equal(result.status, 0);
  const run = (...args) => {
    const proc = spawnSync(
      result.stdout.trim(),
      ["-nostdin", "-loglevel", "error", "-xerror", ...args],
      { stdio: "inherit" },
    );
    assert.equal(proc.status, 0);
  };
  const length = scenes.length * seconds,
    frames = length * fps;
  const filters = [
    "[0:v]format=yuv420p,framerate=fps=24:interp_start=249:interp_end=255:scene=100[film]",
    "color=c=0x79eace:s=1920x7:r=24[bar]",
    "[film][bar]overlay=x='-w+W*t/" +
      length +
      "':y=H-h:shortest=1,fade=in:n=9,fade=out:s=" +
      (frames - 12) +
      ":n=11",
  ].join(";");
  run(
    "-y",
    "-framerate",
    "1/" + seconds,
    "-i",
    root + "/%02d.png",
    "-filter_complex",
    filters,
    "-frames:v",
    String(frames),
    "-an",
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    "-threads",
    "4",
    "-preset",
    "veryfast",
    "-crf",
    "16",
    "-movflags",
    "+faststart",
    output + ".mp4",
  );
  run(
    "-i",
    output + ".mp4",
    "-progress",
    root + "/decode.txt",
    "-f",
    "null",
    "-",
  );
  assert.match(
    readFileSync(root + "/decode.txt", "utf8"),
    new RegExp("^frame=" + frames + "$", "m"),
  );
}
async function main() {
  mkdirSync(root, { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      viewport: { width: 1370, height: 1500 },
      deviceScaleFactor: 2,
      reducedMotion: "reduce",
    });
    const card = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
    });
    const errors = [];
    page.setDefaultTimeout(5500);
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route(/^https?:/, (route) => {
      if (new URL(route.request().url()).origin === origin)
        return route.continue();
      errors.push("Unexpected external asset");
      return route.abort();
    });
    await page.goto(origin + "/investigate");
    await page.locator(".ix-dark").waitFor();
    let transcript =
      "# Release Intelligence · One payment, two refunds\n\n[Watch the 88-second silent walkthrough](Release-Intelligence-v10.mp4) · [Read the v10 study](../docs/V10.md) · [Open the local investigation](http://127.0.0.1:3000/investigate)\n\n**Erdal Kilic · v10 investigation workspace**\n\nThis film follows a synthetic refund through a live local comparison, recorded engineering studies and a browser-only import. The captions and actions below provide a printable alternative. Timestamps mark the start of each scene.\n\n";
    for (const [i, [chapter, title, body, action, key]] of scenes.entries()) {
      const { image, box, area } = await capture(page, key);
      const scale = Math.min(996 / box.width, 805 / box.height);
      const w = box.width * scale,
        h = box.height * scale;
      const accent = [1, 3, 5, 6, 8, 9].includes(i) ? "#ffb38f" : "#83eed7";
      const label =
        i < 3
          ? "Local execution"
          : i < 9
            ? "Recorded study"
            : "Imported results";
      const time = stamp(i);
      transcript +=
        "## " +
        time +
        " · " +
        chapter +
        "\n\n**" +
        title +
        "** " +
        body +
        "\n\n" +
        action +
        "\n\n";
      await card.setContent(`<style>
 @font-face{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,${font})}
 *{box-sizing:border-box}
 body{margin:0;background:radial-gradient(ellipse 830px 700px at 77% 48%,#19475b,#0b2435 81%,#0a2132);font:26px Inter;color:#f8fbfb;letter-spacing:-.028em}
 header,footer{display:flex;align-items:center;justify-content:space-between;position:absolute;left:85px;right:85px}
 header{top:53px;font-size:30px;font-weight:650;letter-spacing:-.04em}
 header span{display:flex;gap:16px;align-items:center}
 small{font-size:18px;letter-spacing:.125em;text-transform:uppercase;font-weight:640;color:#a7c5d5}
 article{position:absolute;left:85px;width:665px;top:49%;transform:translateY(-50%)}
 article small{color:${accent};font-size:22px}
 h1{font-size:82px;line-height:1.04;font-weight:650;letter-spacing:-.056em;margin:35px 0 30px;text-wrap:balance}
 p{font-size:33px;line-height:1.45;color:#c8dce6;letter-spacing:-.02em;text-wrap:pretty;margin:0;width:620px}
 figure{margin:0;position:absolute;left:${1330 - w / 2}px;top:${540 - h / 2}px;width:${w}px;height:${h}px;border-radius:22px;overflow:hidden;box-shadow:0 30px 70px #020f2050,0 0 0 1px #9ddbe644}
 img{width:100%;height:100%}
 i{position:absolute;left:${(area.x - box.x) * scale - 7}px;top:${(area.y - box.y) * scale - 7}px;width:${area.width * scale + 14}px;height:${area.height * scale + 14}px;border:3px solid ${i < 3 ? accent : "#0e9084"};border-radius:14px}
 footer{bottom:49px;color:#b6ceda;font-size:22px;letter-spacing:-.012em}
 footer span:last-child{font-variant-numeric:tabular-nums}
 aside{display:flex;gap:7px}
 b{height:6px;border-radius:3px;width:45px;background:#375668}
 </style><header><span><svg width="41" height="34" viewBox="0 0 41 34"><path d="M1 16h9l6-12 9 26 6-14h9" fill="none" stroke="#83eed7" stroke-width="4" stroke-linejoin="round"/></svg>Release Intelligence</span><small>v10 &nbsp; / &nbsp; ${label}</small></header>
 <article><small>${pad(i + 1)} &nbsp; / &nbsp; ${chapter}</small><h1>${title}</h1><p>${body}</p></article>
 <figure><img src="data:image/png;base64,${image.toString("base64")}"><i></i></figure>
 <footer><span>Erdal Kilic &nbsp; / &nbsp; Quality engineering</span><aside>${scenes.map((_, k) => '<b style="background:' + (k === i ? accent : k < i ? "#80b5bc" : "#375668") + '"></b>').join("")}</aside><span>${time} &nbsp; / &nbsp; ${stamp(scenes.length)}</span></footer>`);
      await card.evaluate(async () => {
        await document.fonts.ready;
        await document.querySelector("img").decode();
      });
      assert.ok(
        await card.evaluate(() =>
          ["article", "figure"].every((s) => {
            const r = document.querySelector(s).getBoundingClientRect();
            return r.top >= 120 && r.bottom < 956 && r.right < 1870;
          }),
        ),
      );
      await card.screenshot({ path: root + "/" + pad(i) + ".png" });
    }
    assert.deepEqual(errors, []);
    writeFileSync(output + ".md", transcript.trim() + "\n");
  } finally {
    await browser.close();
  }
  encode();
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
