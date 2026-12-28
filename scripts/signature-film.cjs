/* Capture the v12.9 decision film from an already running local preview. */
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const { mkdirSync, readFileSync, writeFileSync } = require("node:fs");
const { chromium } = require("playwright");
const root = ".local/signature-film129";
const output = "showcase/Release-Intelligence-v12.9";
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
    "Release Intelligence",
    "Would you ship this merge?",
    "Two refunds pass separately. Together they return $110 on a $100 payment. Compare separate experiments that check the same payment rule.",
  ],
  [
    "Decision",
    "Two successes. One overpayment.",
    "Order 240 received $60 from the wallet and $50 from the portal. Both requests succeeded. Hold the release.",
    "overview",
    ".dc-hero",
  ],
  [
    "Git history",
    "The risk appears at the merge.",
    "The branches pass on separate orders. Enable both flags together and the two channels share one payment.",
    "change",
    ".dc-grid",
  ],
  [
    "Test coverage",
    "Check the sum across both channels.",
    "Add the total credits check. The same candidate now fails. The branch and concurrency studies use separate fixtures.",
    "assertion",
    ".dc-grid",
    "Add total credits check",
  ],
  [
    "Exposure",
    "99.9% matched. All ten concurrent orders failed.",
    "At full exposure the ten overpayments total $100. Rolling back the code leaves those credits to correct.",
    "impact",
    ".dc-grid",
  ],
  [
    "Repair comparison",
    "Rejecting every second credit loses $40.",
    "The $60 and $40 split is valid. A simulated blanket rejection appears safe on overpayments but underpays this customer.",
    "compare",
    ".sc-compare",
    "Valid split",
  ],
  [
    "Boundary check",
    "One extra cent changes the decision.",
    "The second request is now $40.01. It must be refused in full. Only the shared limit passes all three examples.",
    "compare",
    ".sc-compare",
    "One cent over",
  ],
  [
    "Database trials",
    "The second writer waited. Was that enough?",
    "Two PostgreSQL sessions read the same balance. The second update waits in both runs. Only the repair checks the balance again.",
    "database",
    ".rfdb-results",
    "Run 12 trials",
  ],
  [
    "Live verification",
    "Replay the repair before exporting.",
    "Run all three controls on the local service. The dashboard verifies the ordered credits and recomputes each receipt fingerprint.",
    "repair",
    ".dc-grid",
    "Run three controls",
  ],
  [
    "Saved evidence",
    "A missing check and a failed check differ.",
    "The receipt preserves the selected tests and 5% exposure. Reopening it checks every field. Restoring choices never creates fresh results.",
    "review",
    ".dc-grid",
  ],
  [
    "Independent AI audit",
    "The program, test and AI share one mistake.",
    "On a separate utility bill, the program, test and Qwen all approved 1,831 cents. Moving unit 51 to the correct tier adds four cents.",
    "counsel",
    ".sc-reason",
    "Next calculation step",
  ],
  [
    "Workload",
    "Independent checks stopped 16 unsafe approvals.",
    "On these 48 receipts, arithmetic alone made the same 16 approvals as the hybrid. Qwen was exact on 22. Workload is modeled.",
    "counsel",
    ".sc-cost",
  ],
  [
    "Java · Green build",
    "Two tests passed. Who checked leap day?",
    "In a separate Java project, a Git change marks books late on their due date. The two passing tests cover only the days before and after.",
    "java-candidate",
    "#regression-board",
  ],
  [
    "Java · Generated test",
    "One assertion failed, then passed unchanged.",
    "A rule generates a JUnit check for February 29. It fails on the change and passes on the repair. All three checks pass. A reviewer decides.",
    "java-repair",
    "#regression-board",
  ],
  [
    "Release review",
    "Hold the refund release. Verify the repair.",
    "A passing repair replay covers three controls. The original candidate still fails. A person owns the release decision.",
    "present-repair",
    ".sp-body",
  ],
];
const icon = readFileSync("app/icon.svg", "utf8");
const styles = `@font-face{font-family:Inter;src:url(data:font/woff2;base64,${font})}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,sans-serif;font-feature-settings:'tnum';color:#f3fbff;background:#0b2331}
article{width:1920px;height:1080px;overflow:hidden;position:relative;background:radial-gradient(ellipse at 90% 4%,#17475a 0%,transparent 58%),linear-gradient(118deg,#091f2d,#102f40);padding:52px 105px}
article:before{content:'';position:absolute;inset:0;background-image:radial-gradient(#83ecde36 1.6px,transparent 1.6px);background-size:26px 26px;mask-image:linear-gradient(100deg,transparent 38%,black);pointer-events:none}
header,.brand,footer{display:flex;align-items:center;justify-content:space-between;position:relative}
.brand{gap:17px;font-size:31px;font-weight:720;letter-spacing:-1.3px}
.brand svg{background:white;border-radius:13px;width:52px;height:52px;padding:5px}
small{color:#8cebd5;letter-spacing:3px;font-size:21px;text-transform:uppercase;font-weight:750}
h1{font-size:62px;font-weight:740;letter-spacing:-2.7px;margin:34px 0 22px;line-height:1.09}
figure{margin:0;display:flex;align-items:center;justify-content:center;height:660px}
img{max-width:100%;max-height:640px;border-radius:18px;box-shadow:0 24px 42px #00111c59;position:relative}
img[data-view=".sc-reason"]{padding:24px;background:white}
img[data-view=".sp-body"]{padding:0 55px;background:#0b2331;border:1px solid #4b7180}
img[data-view=".dc-hero"]{border-radius:40px}
footer{height:135px;border-top:1px solid #6293a5a8;gap:64px;line-height:1.4;font-size:32px;color:#e0eff5;letter-spacing:-.5px}
footer b{white-space:nowrap;font-size:24px;color:#8cebd5;letter-spacing:1.5px}
.cover{height:760px;padding:76px 102px}
.cover h1{font-size:128px;letter-spacing:-7px;font-weight:780;margin:60px 0 44px;line-height:.98}
em{font-style:normal;color:#90edd6}
p{font-size:35px;line-height:1.42;font-weight:500;margin:0;color:#cfe3ea;letter-spacing:-1px}
.signature{position:absolute;bottom:73px;font-size:25px;font-weight:550;color:#bdd8e5;display:flex;align-items:center;gap:24px}
.signature i{display:inline-block;width:45px;height:2px;background:#6fd3c0}
.chart{position:absolute;top:106px;right:64px;width:920px}
.chart text{font-family:Inter;fill:#f4fbff;font-weight:690;font-size:61px;letter-spacing:-2px}
.chart .tag{font-size:23px;font-weight:640;letter-spacing:2px;fill:#a6ccd8}
.chart .alert{fill:#ffc596;font-size:33px;letter-spacing:-.8px}
.intro{padding:120px 0 0}
.intro footer{margin:20px 102px 0}
`;
const cover = `<article class="cover"><header><div class="brand">${icon}<small>Release engineering &nbsp; / &nbsp; V12.9</small></div></header>
<h1>Release<br><em>Intelligence</em></h1>
<p>Know what changed. Know what was tested.<br>Know what risk remains.</p>
<div class="signature">Erdal Kilic <i></i> Independent SDET project</div>
<svg class="chart" viewBox="0 0 920 560" fill="none" aria-label="A wallet and portal issue $110 in credits on a $100 payment">
<defs><linearGradient id="line"><stop stop-color="#79e7cd"/><stop offset="1" stop-color="#ffc596"/></linearGradient></defs>
<rect x="532" y="102" width="364" height="356" rx="38" fill="#113445" stroke="#61899b" stroke-width="2"/>
<path d="M222 124 H309 C425 124 350 280 470 280 H533 M222 436 H309 C425 436 350 280 470 280 H533" stroke="url(#line)" stroke-width="6"/>
<g stroke="#132f40" stroke-width="8" fill="#87edd3"><circle cx="222" cy="124" r="17"/><circle cx="222" cy="436" r="17"/><circle cx="532" cy="280" r="17" fill="#ffc596"/></g>
<text x="40" y="90" class="tag">WALLET</text><text x="36" y="157">$60</text>
<text x="40" y="402" class="tag">PORTAL</text><text x="36" y="469">$50</text>
<text x="585" y="178" class="tag">TOTAL POSTED</text><text x="579" y="274" style="font-size:94px">$110</text>
<path d="M585 311 H840" stroke="#587c8a" stroke-width="2"/>
<text x="585" y="373" class="alert">$10 over limit</text><text x="585" y="416" style="font-size:27px;fill:#c7dfe6;letter-spacing:0">$100 payment</text></svg></article>`;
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
  assert.equal(scenes.length, 15);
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
      viewport: { width: 1280, height: 1280 },
      deviceScaleFactor: 2,
      reducedMotion: "reduce",
    });
    const card = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
    });
    const errors = [];
    page.setDefaultTimeout(7500);
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route(/^https?:/, (r) => {
      if (new URL(r.request().url()).origin === origin) return r.continue();
      errors.push("Unexpected external asset");
      return r.abort();
    });
    async function render(contents) {
      await card.setContent(
        '<meta charset="utf-8"><style>' + styles + "</style>" + contents,
      );
      await card.evaluate(() => document.fonts.ready);
      await card.evaluate(() =>
        Promise.all([...document.images].map((img) => img.decode())),
      );
    }
    await render(cover);
    await card
      .locator("article")
      .screenshot({ path: "showcase/signature-v12.9.png" });
    let transcript =
      "# Release Intelligence · The decision\n\n[Watch the film](Release-Intelligence-v12.9.mp4) · 02:00 · Silent · Synthetic cases · [Read the engineering case study](../docs/CASE12.md)\n\n";
    for (const [
      i,
      [label, title, caption, route, selector, action],
    ] of scenes.entries()) {
      let panel = "";
      if (route) {
        if (route === "present-repair")
          await page.setViewportSize({ width: 1280, height: 720 });
        if (route.startsWith("java-")) {
          const phase = route.slice(5);
          await page.goto(origin + "/regression#" + phase);
          await page.locator('main[data-regression="' + phase + '"]').waitFor();
        } else {
          await page.goto(origin + "/decision#" + route);
          await page.locator('main[data-decision="' + route + '"]').waitFor();
        }
        if (action) await page.getByRole("button", { name: action }).click();
        if (route === "database") {
          await page
            .getByText("12 / 12 trials verified")
            .first()
            .waitFor({ timeout: 20000 });
        }
        if (route === "review") {
          await page
            .getByLabel("Saved decision JSON")
            .setInputFiles("evaluation/v12.4/review.json");
          await page.getByText("Restore review", { exact: true }).waitFor();
        }
        if (route === "repair")
          await page.getByText("Download decision").waitFor();
        if (route === "counsel" && action) {
          await page.getByRole("button", { name: action }).click();
          await page.locator(".sc-reasoning").waitFor();
          assert.match(await page.locator(selector).innerText(), /C72873/);
        }
        await page.evaluate(() => document.fonts.ready);
        const shot = await page
          .locator(selector)
          .screenshot({ animations: "disabled" });
        panel =
          '<img data-view="' +
          selector +
          '" alt="Dashboard" src="data:image/png;base64,' +
          shot.toString("base64") +
          '">';
      }
      const index = pad(i + 1) + " / " + scenes.length;
      const footer =
        "<footer><span>" + caption + "</span><b>" + index + "</b></footer>";
      await render(
        i
          ? `<article><header><div class="brand">${icon}Release Intelligence</div><small>V12.9 &nbsp; / &nbsp; ${label}</small></header><h1>${title}</h1><figure>${panel}</figure>${footer}</article>`
          : `<article class="intro">${cover}${footer}</article>`,
      );
      const heading = card.locator("h1");
      assert.ok(await heading.count());
      const bottom = await card
        .locator("footer")
        .evaluate((f) =>
          Math.max(
            f.getBoundingClientRect().bottom,
            f.firstChild.getBoundingClientRect().bottom,
          ),
        );
      assert.ok(bottom <= 1072, "Frame overflow at " + label);
      await card.screenshot({ path: root + "/" + pad(i) + ".png" });
      console.log(stamp(i), label);
      transcript +=
        "## " + stamp(i) + " · " + title + "\n\n" + caption + "\n\n";
    }
    assert.deepEqual(errors, []);
    writeFileSync(output + ".md", transcript.trimEnd() + "\n");
  } finally {
    await browser.close();
  }
  encode();
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
