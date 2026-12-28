// Compose the silent 120-second tour from the same local HTML that ships in the kit.
// Every frame showing a computed result is captured after a browser assertion.
const assert = require("node:assert/strict");
const { chromium, expect } = require("@playwright/test");
const { execFileSync } = require("node:child_process");
const {
  mkdirSync,
  readFileSync,
  writeFileSync,
  copyFileSync,
} = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");

process.chdir(resolve(__dirname, ".."));
const folder = ".local/film156";
const name = "Release-Intelligence-v15.0.0";
const input = pathToFileURL(resolve("demo/interactive/index.html")).href;
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const pad = (n) => String(n).padStart(2, "0");
const stamp = (sec) => pad(Math.floor(sec / 60)) + ":" + pad(sec % 60);
const encode = (value) =>
  value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const chapters = [
  [
    "The decision",
    "Would you ship this build?",
    "A Java change passes two tests. Before you approve it, check which price the tests skipped.",
    "$1.04 and $1.06 passed. The $1.05 purchase was untested.",
    "case-review",
    ".rv-columns",
    /\$1\.05/,
  ],
  [
    "The change",
    "One price tests the promise.",
    "Ten percent of $1.05 is 10.5 cents. The written rule says to round that up to 11 cents.",
    "The diff replaces the original calculation with half-even rounding. Both existing tests still pass.",
    "home",
    ".sx-sample",
    /HALF_EVEN/,
  ],
  [
    "The experiment",
    "A printout can pass.",
    "I kept the code fixed and changed the test. Printing 10 cents passed. Asserting 11 cents failed.",
    "The tour shows three passing tests without the assertion. The stronger suite has one failure.",
    "one-minute",
    ".sx-reel",
    /10¢ of 11¢/,
    "Next scene",
  ],
  [
    "The architecture",
    "Follow the failed check.",
    "The policy names the required test. Maven reports what happened. The Python CLI blocks this change.",
    "The failed JUnit check leads to BLOCK. The reviewer can keep the assertion and fix the code.",
    "portfolio",
    ".pf-board",
    /Required test failed/,
    "Add assertion",
  ],
  [
    "The repair",
    "Keep the same assertion.",
    "I restored the rounding rule. The check now passes. A reviewer still needs to verify who ran it.",
    "The repaired build has three passing tests. Mapped checks passed is a limited result, not release approval.",
    "portfolio",
    ".pf-board",
    /MAPPED CHECKS PASSED/,
    "Repair code",
  ],
  [
    "The independent check",
    "How many prices were wrong?",
    "I compared every whole-cent purchase from $0 to $100 with a separate calculation.",
    "Across 10,001 values, 500 differed in the proposed change and zero differed after the repair.",
    "one-minute",
    ".sx-reel",
    /500/,
    "3 · Repair",
  ],
  [
    "WebKit investigation",
    "I typed $333.33. WebKit kept $25.",
    "A late focus change interrupted the edit. I replayed the same payment and changed only the focus order.",
    "Before the fix the panel takes focus last. After the fix the payment field keeps focus and the first debit leaves $666.67.",
    "payment-focus",
    ".pc-sheet",
    /\$975\.00/,
    "Request 1",
  ],
  [
    "Replaying the bug",
    "Three replies go missing.",
    "The faulty provider retries the charge. Compare both runs with the safe balance.",
    "The three columns follow the first three requests. Three $333.33 debits leave $0.01 on the faulty build. The safe balance stays at $666.67.",
    "payment-focus",
    ".pc-sheet",
    /\$0\.01/,
    "Request 3",
  ],
  [
    "Reading the result",
    "The fourth attempt tells us why.",
    "The faulty build rejects a fourth $333.33 debit. The safe implementation debits just once and leaves $666.67.",
    "Before the input fix four $25 debits left $900.00. Afterward the faulty balance is $0.01. The new amount reached the simulator. The retry bug remains.",
    "payment-focus",
    ".pc-sheet",
    /409/,
    "Request 4",
  ],
  [
    "Another WebKit case",
    "Can a button be ready too early?",
    "Two hosted tests timed out. Delaying JavaScript reveals a possible explanation. The timeouts alone cannot prove it.",
    "The earlier queue control is enabled before scripts attach. The repaired control stays disabled until ready. Both work after scripts load.",
    "regression-story",
    ".pc-sheet",
    /Enabled too early/,
  ],
  [
    "Reviewing my own work",
    "Eight green proposals.",
    "All 8 proposals lacked a tested merge. Two also lacked hosted image checks.",
    "The archived Node runtime proposal is blocked for missing image evidence. Local checks are recorded separately.",
    "engineering",
    ".pc-sheet",
    /BLOCK/,
    "Our own changes",
  ],
  [
    "Testing the merge",
    "What did the run actually test?",
    "The other six proposals need review. My new workflow tests the combined tree separately from the proposed branch.",
    "The Maven Compiler proposal has a green head check. The recorded review still needs a merge run.",
    "engineering",
    ".pc-sheet",
    /Merge run needed/,
    "Our own changes",
    "1",
  ],
  [
    "AI evaluation",
    "Six replies. One disputed edit.",
    "Five assistants returned usable answers. Four chose SAFE for edit seven. One chose a probe that missed it.",
    "The comparison shows first replies to eight synthetic edits. The parser rejected one batch. This exercise does not rank the models.",
    "ai-evaluation",
    ".ai-columns",
    /Invalid/,
  ],
  [
    "A separate blind study",
    "Certain, and still wrong.",
    "Qwen gave 91 answers at 100% confidence. It got 73 right. It approved 18 shared mistakes.",
    "The billing study contains 120 synthetic receipts. A separate check built from the generating rules got all 120 right.",
    "ai-evaluation",
    ".ai-columns",
    /73\/91/,
    "Confidence",
  ],
  [
    "Your turn",
    "Which evidence would you trust?",
    "Take the five-minute challenge. Decide, inspect the evidence and save your own review.",
    "The opening screen offers the five decisions, a 60-second tour and the engineering portfolio. The portfolio connects the architecture, WebKit replay and AI results.",
    "home",
    ".sx-hero",
    /Engineering portfolio/,
  ],
];

const logo =
  '<svg aria-hidden="true" viewBox="0 0 24 24" width="51" height="51" stroke="#88ecd6" stroke-width="2" fill="none" stroke-linejoin="round"><path d="M12 2L23 7 12 12 1 7ZM1 12L12 17 23 12M1 17L12 22 23 17"/></svg>';
function layout(i, shot) {
  const labels = [
    "The missing input     /     $1.05",
    "Rounding rule     /     Half up",
    "Expected 11¢     /     Received 10¢",
    "Decision     /     Block",
    "Next step     /     Human review",
    "Mismatches     /     500 → 0",
    "Input     /     $25.00 → $333.33",
    "Faulty replay     /     Three debits",
    "Safe balance     /     $666.67",
    "One hypothesis     /     Input timing",
    "Historical evidence     /     2 blocks",
    "Historical evidence     /     6 reviews",
    "Edit 7     /     4 of 5 chose SAFE",
    "At 100% confidence     /     18 errors",
    "Choose     /     Five-minute challenge",
  ];
  const [topic, title, body] = chapters[i];
  return (
    '<!doctype html><meta charset="utf-8"><style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,' +
    font +
    ');font-weight:100 900}*{box-sizing:border-box}body{margin:0;background:#0b283b;color:white;font:32px Inter;height:1080px;padding:0 80px}header,footer,.brand{display:flex;align-items:center;justify-content:space-between}header,footer{height:130px}header{border-bottom:2px solid #29495a}.brand{gap:18px;font-weight:720;letter-spacing:-1.2px}small{font-size:24px;color:#d1e4ec}main{height:820px;display:grid;grid-template-columns:595px 1110px;gap:55px;align-items:center}aside{background:#f4f7fa;border-radius:36px;overflow:hidden;display:grid;place-items:center;padding:25px 20px;max-height:780px;box-shadow:0 16px 44px #03131e66}img{display:block;width:1070px;max-height:730px;object-fit:contain}em{display:block;margin-top:38px;font:650 25px Inter;white-space:pre;color:#93f1d8;padding:10px 0 10px 20px;border-left:4px solid #93f1d8}article{padding-bottom:5px}strong{font-weight:700;font-size:24px;text-transform:uppercase;letter-spacing:3px;color:#88ecd6}h1{font-size:69px;line-height:1.06;letter-spacing:-3px;margin:34px 0 30px;font-weight:745;text-wrap:balance}p{font-size:34px;color:#d7e8ee;line-height:1.43;margin:0;text-wrap:pretty}footer{border-top:2px solid #29495a;color:#c7dfe8;font-size:25px}b{font-size:27px;color:#88ecd6;font-weight:630}code{font:600 25px Inter;font-variant-numeric:tabular-nums;color:white}</style><header><div class="brand">' +
    logo +
    " Release Intelligence</div><small>Independent SDET project &nbsp; / &nbsp; v15.0.0</small></header><main><article><strong>" +
    pad(i + 1) +
    " &nbsp; / &nbsp; " +
    encode(topic) +
    "</strong><h1>" +
    encode(title) +
    "</h1><p>" +
    encode(body) +
    "</p><em>" +
    encode(labels[i]) +
    '</em></article><aside><img src="data:image/png;base64,' +
    shot +
    '"></aside></main><footer><b>Erdal Kilic</b><span>' +
    (i < 6
      ? "Synthetic Java rebate"
      : i < 9
        ? "WebKit replay · Synthetic payments"
        : i < 12
          ? "Archived GitHub evidence"
          : "Recorded exercises · Synthetic data") +
    "</span><code>" +
    stamp(i * 8) +
    " &nbsp; / &nbsp; 02:00</code></footer>"
  );
}

async function capture() {
  mkdirSync(folder, { recursive: true });
  const browser = await chromium.launch();
  const errors = [];
  let transcript =
    "# Release Intelligence · When a passing test misses the problem\n\n[Watch the demonstration](" +
    name +
    ".mp4) · 02:00 · Silent · [Study notes](../docs/DELIVERY15.md) · [Case study](" +
    name +
    ".pdf)\n";
  let index = 0;
  try {
    const ui = await browser.newPage({
      viewport: { width: 1030, height: 1050 },
      deviceScaleFactor: 1.5,
      reducedMotion: "reduce",
    });
    const film = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
    });
    for (const page of [ui, film]) {
      await page.route(/^https?:/, (r) => {
        errors.push(r.request().url());
        return r.abort();
      });
      page.on("pageerror", (e) => errors.push(e.message));
    }
    for (const [
      i,
      [, title, body, detail, route, css, match, button, select],
    ] of chapters.entries()) {
      await ui.goto(input + "#" + route);
      const main = ui.locator('main[data-exercise="' + route + '"]');
      await expect(main).toBeVisible();
      const click = (text) =>
        main.getByRole("button", { name: text, exact: true }).click();
      const node = main.locator(css).first();
      async function still() {
        await ui.evaluate(() => document.fonts.ready);
        await ui.mouse.move(1, 1);
        const png = await node.screenshot({ animations: "disabled" });
        await film.setContent(layout(i, png.toString("base64")));
        const ok = await film.evaluate(async () => {
          await document.fonts.ready;
          await document.images[0].decode();
          return [...document.querySelectorAll("article,aside")].every(
            (el) =>
              el.scrollWidth <= el.clientWidth + 1 &&
              el.getBoundingClientRect().bottom <= 950 &&
              el.getBoundingClientRect().top >= 130,
          );
        });
        assert.ok(ok, "Overflow on chapter " + (i + 1));
        await film.screenshot({
          path: folder + "/frame-" + pad(index++) + ".png",
        });
      }
      function repeat() {
        copyFileSync(
          folder + "/frame-" + pad(index - 1) + ".png",
          folder + "/frame-" + pad(index) + ".png",
        );
        index++;
      }
      if (i === 0) {
        await expect(node).toContainText(match);
        await still();
        repeat();
        await main.locator(".rv-option").nth(1).click();
        await expect(node).toContainText("Next chapter");
        await still();
        repeat();
      } else if (i === 3) {
        await expect(node).toContainText("Required test missing");
        await still();
        await click(button);
        await expect(node).toContainText(match);
        await still();
        repeat();
        repeat();
      } else if (i === 9) {
        await expect(node).toContainText(match);
        await still();
        repeat();
        await click("Next stage");
        await still();
        await click("Next stage");
        await expect(node).toContainText("Action confirmed");
        await still();
      } else if (i === 7) {
        for (const n of [1, 2, 3, 3]) {
          await click("Request " + n);
          await expect(node).toContainText(
            ["$666.67", "$333.34", "$0.01"][n - 1],
          );
          await still();
        }
      } else {
        if (button) await click(button);
        if (select) await main.locator("select").first().selectOption(select);
        await expect(node).toContainText(match);
        await still();
        for (let j = 1; j < 4; j++) repeat();
      }
      transcript +=
        "\n## " +
        stamp(i * 8) +
        " · " +
        title +
        "\n\n" +
        body +
        "\n\n" +
        detail +
        "\n";
      console.log(stamp(i * 8), title);
    }
    assert.deepEqual(errors, []);
    assert.equal(index, 60);
    writeFileSync(folder + "/" + name + ".md", transcript);
  } finally {
    await browser.close();
  }
}
function render() {
  const exe =
    process.env.FFMPEG ||
    execFileSync(
      ".venv/bin/python",
      ["-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
      { encoding: "utf8" },
    ).trim();
  const ff = (options) =>
    execFileSync(
      exe,
      ["-nostdin", "-loglevel", "error", "-xerror", "-y", ...options],
      { stdio: "inherit" },
    );
  const out = folder + "/" + name + ".mp4";
  ff([
    "-framerate",
    "1/2",
    "-i",
    folder + "/frame-%02d.png",
    "-filter_complex",
    "[0:v]fps=24,format=yuv420p[base];color=c=0x88ecd6:s=1920x8:r=24:d=120[line];[base][line]overlay=x='-w+w*t/120':y=1072:shortest=1[v]",
    "-map",
    "[v]",
    "-frames:v",
    "2880",
    "-an",
    "-vcodec",
    "libx264",
    "-crf",
    "16",
    "-pix_fmt",
    "yuv420p",
    "-threads",
    "4",
    "-preset",
    "fast",
    "-movflags",
    "+faststart",
    out,
  ]);
  ff(["-i", out, "-progress", folder + "/decode.txt", "-f", "null", "-"]);
  assert.match(readFileSync(folder + "/decode.txt", "utf8"), /^frame=2880$/m);
  for (const extension of [".md", ".mp4"])
    copyFileSync(
      folder + "/" + name + extension,
      "showcase/" + name + extension,
    );
  console.log("Decoded 2,880 frames · 24 fps · 120 seconds");
}
(async () => {
  const mode = process.argv[2];
  assert.ok(["--proof", "--build"].includes(mode), "Choose --proof or --build");
  await capture();
  if (mode === "--build") render();
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
