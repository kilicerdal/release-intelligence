// Capture real local UI states and compose a silent one-minute case study.
const { chromium, expect } = require("@playwright/test");
const { readFileSync, mkdirSync, writeFileSync } = require("node:fs");
const { execFileSync } = require("node:child_process");
const directory = ".local/spotlight";
const output = "showcase/Release-Intelligence-60s";
const baseURL = "http://127.0.0.1:" + (process.env.RI_WEB_PORT || 3000);
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const logo = readFileSync("app/icon.svg", "utf8");
const baseStyle = `
@font-face {font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}
*{box-sizing:border-box}body{font-family:Inter,sans-serif;margin:0;overflow:hidden;color:#f6fffe;background:#0d283a;letter-spacing:-.02em}
main{position:relative;isolation:isolate;width:1280px;height:100vh;background:radial-gradient(ellipse at 95% 73%,#135660,transparent 58%),linear-gradient(110deg,#0d2538,#0d3041);overflow:hidden}
main:before{content:"";position:absolute;inset:0;z-index:-1;background:radial-gradient(circle,#b0f7ea45 1px,transparent 1.2px) 0 0/19px 19px;mask-image:linear-gradient(110deg,transparent 26%,#000 90%)}
header{display:flex;align-items:center;font-size:31px;font-weight:710;letter-spacing:-1.45px;gap:14px}
header svg{width:44px;background:white;padding:3px;border-radius:12px}
small{font-weight:680;letter-spacing:2px;color:#9aedda;text-transform:uppercase;font-size:15px}
h1,h2,p{margin:0}strong{color:#95f1d6}
`;
function card() {
  return `<!doctype html><meta charset="utf-8"><style>${baseStyle}
main{padding:0 78px;display:flex;align-items:center;justify-content:space-between}
section{height:480px;display:flex;flex-direction:column;justify-content:space-between}
h1{font-size:76px;line-height:1.015;letter-spacing:-4.5px;font-weight:714}
strong{font-weight:714}section p{margin-top:24px;color:#d1e4eb;font-size:25px;line-height:1.38;letter-spacing:-.72px}
aside{width:434px;border-radius:24px;background:#f9fcfe;color:#122f43;box-shadow:0 30px 58px #00192450;overflow:hidden}
.title{display:flex;justify-content:space-between;align-items:center;background:#d6f6eb;color:#085d57;font-size:15px;letter-spacing:2px;font-weight:730;padding:25px 32px}
section footer{display:flex;align-items:center;gap:18px;color:#b7d3dc;font-size:19px;font-weight:540}footer i{height:1px;background:#588090;width:44px}
main article{padding:32px 32px 0}
.line{display:flex;justify-content:space-between;font-size:22px;line-height:1.43;align-items:center;margin-bottom:21px;color:#465e70}
.line b{font-size:25px;font-weight:680;color:#0d2b40;font-variant-numeric:tabular-nums}
hr{border:0;border-top:2px dashed #bbd0da;margin:26px 0}
.delta{padding:22px 30px;background:#fff0dd;color:#99400d;display:flex;align-items:center;justify-content:space-between;font-weight:620;font-size:22px}
.delta b{font-size:36px;letter-spacing:-1.4px}.trace{position:relative;height:67px;display:flex;justify-content:space-between;margin-bottom:15px}
.trace:before{content:"";position:absolute;left:42px;right:42px;top:12px;border-top:2px dashed #8dabb3}
.trace span{display:grid;justify-items:center;gap:9px;font-size:17px;font-weight:660;color:#94460d;z-index:1}
.trace span:last-child{color:#006e61}.trace i{width:25px;height:25px;background:#f19a50;border:6px solid #ffead0;border-radius:100%}.trace span:last-child i{background:#00877e;border-color:#bcece1}
</style><main><section><header>${logo}Release Intelligence</header>
<div><h1>One recorded debit.<br><strong>$25 missing.</strong></h1><p>Can a payment pass every check<br>and still leave the wrong balance?</p></div>
<footer>Erdal Kilic <i></i> Quality engineering case study</footer></section>
<aside><div class="title">SYNTHETIC PAYMENT <span>CASE 08</span></div>
<article><div class="trace"><span><i></i>Timeout</span><span><i></i>Timeout</span><span><i></i>Settled</span></div>
<hr><div class="line">Starting balance <b>$1,000.00</b></div>
<div class="line">Expected <b>$975.00</b></div>
<div class="line">Observed <b>$950.00</b></div></article>
<div class="delta">Shortfall <b>$25.00</b></div></aside></main>`;
}
const shots = [];
const escapeHTML = (s) => s.replaceAll("&", "&amp;").replaceAll("<", "&lt;");
function scene(label, title, caption, image, number) {
  return `<!doctype html><meta charset="utf-8"><style>${baseStyle}
main{padding:41px 66px 0}
header{font-size:22px;gap:10px;letter-spacing:-.85px}header svg{width:31px;border-radius:8px}small{margin-left:auto;font-size:14px}
h2{margin:24px 0 9px;font-size:49px;letter-spacing:-2.3px;line-height:1.11;font-weight:675}
p{font-size:23px;line-height:1.42;letter-spacing:-.42px;color:#d9e8ed}
figure{margin:0;position:absolute;top:226px;left:66px;width:1148px;height:450px;display:flex;align-items:center;justify-content:center}
img{display:block;max-width:100%;max-height:100%;border-radius:15px;box-shadow:0 18px 45px #0003}
</style><main><header>${logo}Release Intelligence<small>0${number} / 07 &nbsp; · &nbsp; ${escapeHTML(label)}</small></header>
<h2>${escapeHTML(title)}</h2><p>${escapeHTML(caption)}</p>
<figure><img alt="" src="data:image/png;base64,${image.toString("base64")}"></figure></main>`;
}
async function record() {
  mkdirSync(directory, { recursive: true });
  mkdirSync("showcase", { recursive: true });
  const browser = await chromium.launch();
  try {
    const layout = await browser.newPage({
      viewport: { width: 1280, height: 640 },
    });
    const app = await browser.newPage({
      baseURL,
      viewport: { width: 1220, height: 950 },
      deviceScaleFactor: 2,
      reducedMotion: "reduce",
    });
    app.setDefaultTimeout(7000);
    await app.route("**/*", (r) =>
      new URL(r.request().url()).origin === baseURL ? r.continue() : r.abort(),
    );
    const paint = async (html) => {
      await layout.setContent(html);
      await layout.evaluate(() => document.fonts.ready);
      expect(
        await layout.evaluate(() => document.querySelector("main").scrollWidth),
      ).toBe(1280);
    };
    await paint(card());
    await layout.screenshot({ path: "showcase/social-preview.png" });
    await layout.setViewportSize({ width: 1280, height: 720 });
    await layout.screenshot({ path: directory + "/0.png" });
    shots.push([
      5,
      "One recorded debit. $25 missing.",
      "A synthetic $25 payment starts at $1,000. After two timeouts, one debit is recorded and only $950 remains.",
    ]);
    const capture = async (
      duration,
      label,
      title,
      caption,
      locator,
      maxHeight = 430,
    ) => {
      const target = app.locator(locator).first();
      await target.waitFor();
      await app.evaluate(() => document.fonts.ready);
      await target.evaluate((el) =>
        el.scrollIntoView({ behavior: "instant", block: "start" }),
      );
      const box = await target.boundingBox();
      const clip = { ...box, height: Math.min(box.height, maxHeight) };
      if (label === "Live replay") {
        // Keep all three results in frame, excluding the next table.
        const results = await target.getByRole("table").first().boundingBox();
        clip.height = results.y + results.height - box.y + 12;
      }
      const image = await app.screenshot({ clip, animations: "disabled" });
      await paint(scene(label, title, caption, image, shots.length));
      expect(
        await layout
          .locator("p")
          .evaluate((el) => el.getBoundingClientRect().bottom),
      ).toBeLessThan(222);
      await layout.screenshot({
        path: directory + "/" + shots.length + ".png",
      });
      shots.push([duration, title, caption]);
      console.log(label, Math.round(clip.width), Math.round(clip.height));
    };
    await app.goto("/");
    await app.getByText("Needs review", { exact: true }).waitFor();
    await capture(
      7,
      "Simulated PR",
      "Would you release this change?",
      "Nine checks pass. Three reach the changed line. None verifies a retry after a lost confirmation.",
      ".banner",
    );
    await app.goto("/#map/SET-104");
    await app.getByText("Indirect only").waitFor();
    await capture(
      7,
      "Impact map",
      "The gap is one specific behavior.",
      "SET-104 asks whether a payment can be retried safely. Exercising the line alone cannot answer that.",
      ".impact",
    );
    await app.goto("/lab");
    await capture(
      7,
      "Separate case · 08",
      "What if the debit count is correct?",
      "A harder case loses two confirmations. The third request succeeds, but $25 is missing.",
      ".rl-cover",
    );
    await app.goto("/lab#review/8/study");
    const button = (name) => app.getByRole("button", { name }).click();
    await button("Seal and compare");
    await button(/Two lost responses/);
    await app.getByText("A test exposed the defect").waitFor();
    await capture(
      8,
      "Recorded suggestions",
      "The smaller model picked the right test.",
      "Only Qwen 3B chose two lost responses. The rules and 27B chose a replay that missed the fault.",
      ".rl-split",
      534,
    );
    await app.getByText("Run counterexample").click();
    const amount = app.getByLabel("Assert the final balance");
    await amount.uncheck();
    await button("Run three versions");
    await app.getByText("Evidence is incomplete").waitFor();
    await capture(
      8,
      "Live replay",
      "Remove the balance check.",
      "The other assertions pass, including the count of debits. The missing assertion leaves the result incomplete.",
      ".rl-split .rl-pad[aria-live]",
    );
    await amount.check();
    await button("Run three versions");
    await app.getByText("Keep this regression").waitFor();
    await capture(
      10,
      "Live replay",
      "Restore the $975 assertion.",
      "The candidate fails. The repair passes. Reintroducing the fault makes the test fail again.",
      ".rl-split .rl-pad[aria-live]",
    );
    await app.getByText("Human review · Create a practice receipt").click();
    await app.getByLabel("Fictional reviewer").fill("Demo QA lead");
    await app
      .getByLabel("Decision rationale")
      .fill(
        "Hold the candidate. The replay leaves $950 instead of $975. Require a passing balance check before review.",
      );
    await button("Verify and create receipt");
    await app.getByText("Hold candidate · Demo QA lead").waitFor();
    await capture(
      8,
      "Practice decision",
      "A reviewer holds the candidate.",
      "The receipt ties a human decision to the exact replay. No deployment takes place.",
      ".rl-view section:has([role=status])",
    );
  } finally {
    await browser.close();
  }
}
function encode() {
  const ffmpeg = execFileSync(
    ".venv/bin/python",
    ["-c", "import imageio_ffmpeg as f;print(f.get_ffmpeg_exe())"],
    { encoding: "utf8" },
  ).trim();
  let start = 0;
  const args = ["-y", "-loglevel", "error", "-nostdin"];
  const filters = [];
  const lines = [
    "# Release Intelligence in 60 seconds",
    "",
    "[Play the film](Release-Intelligence-60s.mp4) · [Read the engineering case study](../docs/CASE_STUDY.md)",
    "",
    "This silent walkthrough uses captured screens from a running local build. The scripted payment scenarios are synthetic. Model choices are recorded. The replay and practice decision are executed during capture.",
    "",
  ];
  for (const [i, [duration, title, caption]] of shots.entries()) {
    args.push(
      "-loop",
      "1",
      "-framerate",
      "24",
      "-t",
      String(duration),
      "-i",
      directory + "/" + i + ".png",
    );
    const fade = i === 0 ? "" : ",fade=t=in:d=0.16:color=0x0d283a";
    filters.push(
      "[" +
        i +
        ":v]format=yuv420p,setsar=1" +
        fade +
        ",fade=t=out:st=" +
        (duration - 0.16) +
        ":d=0.16:color=0x0d283a[v" +
        i +
        "]",
    );
    lines.push(
      "**0:" + String(start).padStart(2, "0") + " · " + title + "**",
      caption,
      "",
    );
    start += duration;
  }
  expect(start).toBe(60);
  filters.push(
    shots.map((_, i) => "[v" + i + "]").join("") +
      "concat=n=" +
      shots.length +
      ":v=1:a=0,drawbox=x=0:y=ih-6:w=iw:h=6:color=0x234457:t=fill,null[base];color=c=0x7DE5CC:s=1280x6:r=24:d=60[strip];[base][strip]overlay=x='-1280+1280*t/60':y=714:shortest=1[out]",
  );
  execFileSync(ffmpeg, [
    ...args,
    "-filter_complex",
    filters.join(";"),
    "-map",
    "[out]",
    "-an",
    "-c:v",
    "libx264",
    "-crf",
    "16",
    "-threads",
    "4",
    "-preset",
    "fast",
    "-movflags",
    "+faststart",
    "-metadata",
    "title=Release Intelligence in 60 seconds",
    "-metadata",
    "artist=Erdal Kilic",
    output + ".mp4",
  ]);
  const test = execFileSync(
    ffmpeg,
    [
      "-nostdin",
      "-v",
      "error",
      "-xerror",
      "-i",
      output + ".mp4",
      "-progress",
      "pipe:1",
      "-f",
      "null",
      "-",
    ],
    { encoding: "utf8" },
  );
  expect(test).toContain("frame=1440");
  expect(test).toContain("progress=end");
  writeFileSync(output + ".md", lines.join("\n"));
  console.log("Verified 1,440 decoded frames at 24 fps");
}
record()
  .then(encode)
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
