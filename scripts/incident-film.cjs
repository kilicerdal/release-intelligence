/* Use the same checked-in offline UI as the public download. No external assets. */
const { chromium } = require("playwright");
const { mkdirSync, readFileSync, writeFileSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const { spawnSync } = require("node:child_process");
const assert = require("node:assert/strict");
const root = ".local/incident-film",
  output = "showcase/Release-Intelligence-v8";
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const shots = [
  [
    "Decision",
    "Would you ship it?",
    "Three checks passed. Two refunds can now arrive at the same time. The decision is yours.",
    "incident",
  ],
  [
    "Investigation",
    "Both read $100.",
    "One request credits $60. The other credits $50. Each sees the full amount before either writes.",
    "Approve release",
  ],
  [
    "Repair",
    "The second read matters.",
    "Check the remaining balance when the credit posts. The second request now sees $40 and is declined.",
    "Apply the repair",
  ],
  [
    "Recovery",
    "Rollback leaves a debt.",
    "A rollback stops future errors. It leaves $100 in excess credits across ten orders. Reconcile each account.",
    "Check customer balances",
  ],
  [
    "Rollout",
    "99.9% matched.",
    "Ten orders diverged. Every order with concurrent partial refunds was affected. Check the group behind the average.",
    "canary",
  ],
  [
    "Early warning",
    "Pause at order 240.",
    "A single discrepancy flags the first affected group. The one percent aggregate alarm stays silent.",
    "5%",
  ],
  [
    "Test evidence",
    "Ten checks passed.",
    "Three high-value payment tests actually sent $25. An independent registry compares the inputs with the requirements.",
    "proofs",
  ],
  [
    "AI research",
    "Confidence can mislead.",
    "On eight synthetic cases, a local model averaged 99.375% confidence. Only four first answers were exactly right.",
    "Question AI confidence",
  ],
  [
    "Architecture",
    "Trace the decision.",
    "Follow a change through execution, state and policy. Two paths lead back to the same ledger.",
    "systems",
  ],
  [
    "Handoff",
    "Keep the regression.",
    "Download the review. Run the same test against the candidate and the repair. The next reviewer can reproduce the decision.",
    "dossier",
  ],
];
function encode() {
  const result = spawnSync(
    ".venv/bin/python",
    ["-c", "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"],
    { encoding: "utf8" },
  );
  assert.equal(result.status, 0);
  const ffmpeg = result.stdout.trim();
  function run(...args) {
    const proc = spawnSync(
      ffmpeg,
      ["-nostdin", "-loglevel", "error", "-xerror", ...args],
      { stdio: "inherit" },
    );
    assert.equal(proc.status, 0);
  }
  const filter = "fps=24,fade=in:s=0:n=10,fade=out:s=2148:n=12";
  run(
    "-y",
    "-framerate",
    "1/9",
    "-i",
    root + "/%02d.png",
    "-vf",
    filter,
    "-frames:v",
    "2160",
    "-an",
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    "-threads",
    "4",
    "-preset",
    "fast",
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
  assert.match(readFileSync(root + "/decode.txt", "utf8"), /^frame=2160$/m);
}
(async () => {
  mkdirSync(root, { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      viewport: { width: 1360, height: 920 },
      reducedMotion: "reduce",
    });
    const card = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route(/^https?:/, (route) => {
      errors.push(route.request().url());
      return route.abort();
    });
    await page.goto(
      pathToFileURL(resolve("demo/interactive/index.html")).href + "#incident",
    );
    await page.locator(".ir-hero").waitFor();
    let transcript =
      "# Release Intelligence · Incident room\n\n[Watch the 90-second silent film](Release-Intelligence-v8.mp4) · [Try the same exercise](../demo/interactive/index.html)\n\nThe film uses a recording of the offline application with synthetic data. Times below mark each chapter.\n\n";
    for (const [i, [chapter, title, body, action]] of shots.entries()) {
      if (
        ["incident", "proofs", "systems", "canary", "dossier"].includes(action)
      ) {
        await page.evaluate((id) => (location.hash = id), action);
        await page.locator('main[data-incident="' + action + '"]').waitFor();
      } else
        await page.getByRole("button", { name: action, exact: true }).click();
      if (i === 7) await page.getByRole("button", { name: "4 of 8" }).click();
      if (i === 8)
        await page.getByRole("button", { name: "Policy", exact: true }).click();
      await page.evaluate(async () => {
        await document.fonts.ready;
        window.scrollTo(0, 0);
      });
      if (i === 0 || i === 1 || i === 4)
        await page.screenshot({
          path:
            "showcase/" +
            ["incident", "refund", null, null, "rollout"][i] +
            "-v80.png",
        });
      const image = await page.screenshot();
      const stamp = new Date(i * 9000).toISOString().slice(14, 19);
      transcript += "## " + stamp + " · " + title + "\n\n" + body + "\n\n";
      await card.setContent(`<style>
 @font-face{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,${font})}
 *{box-sizing:border-box}body{margin:0;color:#fff;background:#092536;font:24px Inter;letter-spacing:-.02em}
 header,footer{position:absolute;left:78px;right:78px;display:flex;align-items:center;justify-content:space-between}header{top:47px;font-size:26px;font-weight:660}
 small{font-size:18px;font-weight:660;letter-spacing:.14em;text-transform:uppercase;color:#88ead2}
 article{position:absolute;left:78px;top:48%;transform:translateY(-50%);width:450px}
 h1{font-size:66px;font-weight:680;line-height:1.07;letter-spacing:-.055em;margin:28px 0}
 p{font-size:30px;color:#c6dce7;line-height:1.46;text-wrap:pretty}
 img{position:absolute;right:70px;top:120px;width:1240px;border-radius:20px;box-shadow:0 30px 68px #0003}
 footer{bottom:53px;color:#bbd5e1;font-size:20px}div{position:absolute;bottom:0;height:10px;background:#85efd3;width:${(i + 1) * 10}%}
 </style><header>Release Intelligence<small>Northstar &nbsp; / &nbsp; Synthetic exercise</small></header><article><small>${String(i + 1).padStart(2, "0")} &nbsp; / &nbsp; ${chapter}</small><h1>${title}</h1><p>${body}</p></article><img src="data:image/png;base64,${image.toString("base64")}"><footer><span>Quality engineering &nbsp; / &nbsp; Erdal Kilic</span><span>${stamp} &nbsp; / &nbsp; 01:30</span></footer><div></div>`);
      await card.evaluate(() => document.fonts.ready);
      await card.screenshot({
        path: root + "/" + String(i).padStart(2, "0") + ".png",
      });
    }
    assert.deepEqual(errors, []);
    writeFileSync(output + ".md", transcript);
  } finally {
    await browser.close();
  }
  encode();
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
