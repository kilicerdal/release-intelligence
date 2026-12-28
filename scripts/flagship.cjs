// Capture the actual production UI. Compose a silent, captioned walkthrough locally.
const { chromium, expect } = require("@playwright/test");
const { mkdirSync, readFileSync, writeFileSync } = require("node:fs");
const { spawn, execFileSync } = require("node:child_process");
const { once } = require("node:events");
const dir = ".local/flagship";
const base = "showcase/Release-Intelligence-v5-rc2";
const scenes = [];
const fps = 24,
  seconds = 6;
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const logo = readFileSync("app/icon.svg").toString("base64");
const ffmpeg = process.env.FFMPEG || "ffmpeg";
mkdirSync(dir, { recursive: true });
async function capture(browser) {
  const page = await browser.newPage({
    viewport: { width: 1320, height: 1050 },
    baseURL: "http://127.0.0.1:" + (process.env.RI_WEB_PORT || 3000),
    deviceScaleFactor: 1.5,
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(7500);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const visit = async (route) => {
    await page.goto(route);
    await page.evaluate(() => document.fonts.ready);
  };
  const press = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  async function shot(
    section,
    title,
    caption,
    selector,
    end = selector,
    save = null,
  ) {
    const target = page.locator(selector).first(),
      bottom = page.locator(end).first();
    await bottom.waitFor();
    await page.evaluate(() => document.fonts.ready);
    await target.evaluate((el) =>
      el.scrollIntoView({ block: "start", behavior: "instant" }),
    );
    const a = await target.boundingBox(),
      b = await bottom.boundingBox();
    const clip = {
      x: Math.max(0, a.x - 4),
      y: Math.max(0, a.y - 4),
      width: a.width + 8,
      height: b.y + b.height - a.y + 8,
    };
    const source = await page.screenshot({ clip, animations: "disabled" });
    if (save) writeFileSync("showcase/" + save + "-v5.png", source);
    scenes.push({
      section,
      title,
      caption,
      source: "data:image/png;base64," + source.toString("base64"),
    });
  }
  await visit("/studio");
  await page.locator(".st-case").waitFor();
  await page.screenshot({
    path: "showcase/review-v5.png",
    animations: "disabled",
    fullPage: true,
    scale: "css",
  });
  await shot(
    "Northstar   /   Simulated PR #184",
    "Nine checks passed. Would you ship?",
    "A new retry changes how the bank identifies a payment.",
    ".st-case",
  );
  await press("Investigate first");
  await press("Trace the impact");
  await page.locator(".st-map button").nth(3).click();
  await shot(
    "Requirement   /   SET-104",
    "Three checks reached the change.",
    "None tried a second request after the debit posted and the reply went missing.",
    ".st-panel",
  );
  await press("Simulate the retry");
  await press("Request 1");
  await shot(
    "Payment replay   /   Request 01",
    "The bank debits $25. The reply times out.",
    "Every build leaves $975 in the account. The customer still needs confirmation.",
    ".st-playback",
  );
  await press("Request 2");
  await expect(page.locator(".st-result")).toContainText("$25.00 missing");
  await shot(
    "Payment replay   /   Request 02",
    "All three say success. One took $50.",
    "The candidate gives the retry a new key. That lets it debit the same payment twice.",
    ".st-playback",
    ".st-playback",
    "retry",
  );
  await press("$500.01");
  await press("Request 2");
  await shot(
    "Boundary test   /   $500.01",
    "A correct balance can hide a failure.",
    "The partial repair checks funds too early. It rejects a payment that already posted.",
    ".st-playback",
  );
  await visit("/studio#developer");
  await press("Full repair");
  await shot(
    "Developer   /   Full repair",
    "Recognize the debit first.",
    "Only a new posting needs a funds check. A retry should confirm the original payment.",
    ".st-data",
  );
  await visit("/studio#qa");
  await press("Retry $25");
  await press("Retry $500.01");
  await shot(
    "QA engineer   /   Regression suite",
    "Two amounts reveal two different faults.",
    "Check the balance, response, debit count and settlement state together.",
    ".st-data",
    ".st-data",
    "regression",
  );
  await visit("/signals#timeline/R3/R4");
  await expect(page.locator(".sig-number")).toContainText("70");
  await shot(
    "Release signals   /   Six synthetic revisions",
    "The score drops from 85 to 70.",
    "Inspect the remaining failures and contract changes. The score sets review priority.",
    ".sig-hero",
    ".sig-grid",
    "signals",
  );
  await visit("/benchmarks");
  await shot(
    "Mutation testing   /   Baseline",
    "Five faults survive two probes.",
    "A passing result only helps when the test can detect the fault.",
    ".bm-intro",
    ".bm-suite",
  );
  await press("All seven");
  await expect(page.locator(".bm-mutations .bm-ledger")).toContainText(
    "0 survived",
  );
  await shot(
    "Mutation testing   /   Expanded suite",
    "Seven probes expose all six faults.",
    "Each selected failure has a healthy control. These results cover the seeded variants.",
    ".bm-intro",
    ".bm-suite",
  );
  await visit("/trials");
  await shot(
    "AI trials   /   Rainline",
    "Can AI pick a useful test?",
    "One local model scored 7 of 8. The other broke the required response format.",
    ".trial-grid",
  );
  await shot(
    "AI trials   /   Follow-up responses",
    "Three assistants got all eight right.",
    "Each answered once. This small exercise cannot rank providers or compare costs.",
    ".trial-extension .trial-grid",
    ".trial-extension .trial-grid",
    "assistants",
  );
  await visit("/signals#contract/R3/R4");
  await shot(
    "Contract regression   /   OpenAPI 3.1",
    "102 breaks. Zero false alarms.",
    "Checking each allowed value cleared all 84 false alarms on the same 186 cases.",
    'section[aria-labelledby="independent-title"]',
    'section[aria-labelledby="independent-title"]',
    "contract",
  );
  await visit("/source");
  await shot(
    "Public evidence   /   GitHub PR #41",
    "Two green jobs. What did they test?",
    "The public run matches the branch and head. Job results alone cannot prove coverage.",
    ".srp-hero",
  );
  await visit("/studio");
  await press("Investigate first");
  await press("Run the replay");
  await press("Request 2");
  await press("View report");
  const download = page.waitForEvent("download");
  await press("Download PDF");
  await (await download).saveAs("showcase/Northstar-v5-rc2.pdf");
  await shot(
    "Executive brief   /   Erdal Kilic",
    "Hold the release. Ask for both checks.",
    "Try the review yourself. Choose a role, challenge a repair and export your decision.",
    ".st-report",
  );
  expect(errors).toEqual([]);
  expect(scenes.length * seconds).toBe(90);
  await page.close();
}
async function render(browser) {
  const screen = await browser.newPage();
  await screen.setContent(
    "<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64," +
      font +
      ');font-weight:100 900}</style><canvas width="1920" height="1080"></canvas>',
  );
  await screen.evaluate(
    async ({ scenes, logo, fps, seconds }) => {
      const ctx = document
        .querySelector("canvas")
        .getContext("2d", { alpha: false });
      ctx.scale(1.5, 1.5);
      ctx.imageSmoothingQuality = "high";
      const images = await Promise.all(
        [
          ...scenes.map((s) => s.source),
          "data:image/svg+xml;base64," + logo,
        ].map(async (src) => {
          const i = new Image();
          i.src = src;
          await i.decode();
          return i;
        }),
      );
      await document.fonts.load("710 42px Inter");
      const rect = (x, y, w, h, r, color) => {
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.roundRect(x, y, w, h, r);
        ctx.fill();
      };
      const label = (s, x, y, weight, size, color, space, max = 1180) => {
        ctx.font = weight + " " + size + "px Inter";
        ctx.letterSpacing = space + "px";
        ctx.fillStyle = color;
        if (ctx.measureText(s).width > max)
          throw Error("Caption exceeds bounds: " + s);
        ctx.fillText(s, x, y);
      };
      const gradient = ctx.createLinearGradient(0, 0, 1280, 720);
      gradient.addColorStop(0, "#071827");
      gradient.addColorStop(0.65, "#0d3045");
      gradient.addColorStop(1, "#075955");
      const ease = (t) => 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3);
      const frames = fps * seconds;
      window.frame = (index, n) => {
        const s = scenes[index],
          pic = images[index];
        const a = index === 0 ? 1 : ease(n / 11),
          b = index === scenes.length - 1 ? 1 : ease((frames - n) / 8),
          t = n / frames;
        rect(0, 0, 1280, 720, 0, gradient);
        for (let y = 10; y <= 710; y += 19)
          for (let x = 845; x <= 1280; x += 19)
            rect(
              x,
              y,
              1.4,
              1.4,
              1,
              "rgba(166,247,221," + (0.19 * (x - 845)) / 435 + ")",
            );
        rect(50, 27, 30, 30, 8, "#f5fcff");
        ctx.drawImage(images.at(-1), 52, 29, 26, 26);
        label("Release Intelligence", 92, 49, 710, 21, "#f2f9ff", -0.85);
        label(
          String(index + 1).padStart(2, "0") + "   /   15",
          1143,
          48,
          620,
          15,
          "#c2dde4",
          0.5,
        );
        ctx.save();
        ctx.globalAlpha = a * b;
        ctx.translate(0, 11 * (1 - a));
        label(s.section.toUpperCase(), 51, 95, 700, 14, "#82e9d1", 1.9);
        label(s.title, 48, 148, 730, 48, "#fff", -2.3);
        label(s.caption, 50, 185, 480, 23, "#d5e8ec", -0.48);
        ctx.restore();
        ctx.save();
        ctx.globalAlpha = b * (index === 0 ? 1 : ease(n / 14));
        const zoom =
          Math.min(1176 / pic.width, 455 / pic.height) *
          (0.985 + 0.015 * ease(n / 18));
        const w = pic.width * zoom,
          h = pic.height * zoom,
          x = (1280 - w) / 2,
          y = 443 - h / 2 + 22 * (1 - (index === 0 ? 1 : ease(n / 14)));
        ctx.shadowBlur = 35;
        ctx.shadowColor = "#00111d66";
        ctx.shadowOffsetY = 11;
        rect(x, y, w, h, 16, "#f5f9fb");
        ctx.shadowColor = "transparent";
        ctx.clip();
        ctx.drawImage(pic, x, y, w, h);
        ctx.restore();
        for (let i = 0; i < scenes.length; i++) {
          const width = 1180 / scenes.length - 4,
            start = 50 + i * (width + 4);
          rect(start, 695, width, 3, 1.5, "#ffffff38");
          if (index >= i)
            rect(start, 695, width * (i === index ? t : 1), 3, 1.5, "#76efcf");
        }
        return ctx.canvas.toDataURL("image/jpeg", 0.965).split(",")[1];
      };
    },
    { scenes, logo, seconds, fps },
  );
  for (let i = 0; i < scenes.length; i++) {
    const still = await screen.evaluate((i) => window.frame(i, 72), i);
    writeFileSync(
      dir + "/" + String(i).padStart(2, "0") + ".jpg",
      Buffer.from(still, "base64"),
    );
  }
  if (process.argv.includes("--proof")) return;
  const proc = spawn(
    ffmpeg,
    [
      "-nostdin",
      "-v",
      "error",
      "-y",
      "-f",
      "image2pipe",
      "-framerate",
      String(fps),
      "-c:v",
      "mjpeg",
      "-i",
      "pipe:0",
      "-c:v",
      "libx264",
      "-threads",
      "4",
      "-crf",
      "20",
      "-pix_fmt",
      "yuv420p",
      "-movflags",
      "+faststart",
      base + ".mp4",
    ],
    { stdio: ["pipe", "inherit", "inherit"] },
  );
  const done = once(proc, "close");
  for (let i = 0; i < scenes.length; i++) {
    for (let n = 0; n < seconds * fps; n++) {
      const jpeg = await screen.evaluate(
        ([i, n]) => window.frame(i, n),
        [i, n],
      );
      if (!proc.stdin.write(Buffer.from(jpeg, "base64")))
        await once(proc.stdin, "drain");
    }
    console.log(i + 1, scenes[i].title);
  }
  proc.stdin.end();
  expect((await done)[0]).toBe(0);
  const log = execFileSync(
    ffmpeg,
    [
      "-nostdin",
      "-v",
      "error",
      "-xerror",
      "-i",
      base + ".mp4",
      "-progress",
      "pipe:1",
      "-f",
      "null",
      "-",
    ],
    { encoding: "utf8" },
  );
  expect(log).toContain("frame=2160");
  expect(log).toContain("progress=end");
  const timestamp = (i) =>
    new Date(i * seconds * 1000).toISOString().slice(14, 19);
  writeFileSync(
    base + ".md",
    [
      "# Release Intelligence · The missing retry",
      "",
      "[Watch the 90-second film](Release-Intelligence-v5-rc2.mp4) · [Try the exercise](../demo/interactive/index.html) · [Sample brief](Northstar-v5-rc2.pdf)",
      "",
      "Silent walkthrough with on-screen captions. The payment is fictional. Rainline and the contract study are separate evaluations. PR #41 is a recorded public example from another repository.",
      "",
      ...scenes.map(
        (s, i) =>
          "## " +
          timestamp(i) +
          " · " +
          s.section +
          "\n\n**" +
          s.title +
          "** " +
          s.caption +
          "\n",
      ),
      "## Reproduce",
      "",
      "Use the [local production build](../README.md#native-setup), Chromium and FFmpeg with libx264. Run `node scripts/flagship.cjs` from the project root. Set `RI_WEB_PORT` or `FFMPEG` to override the local port or binary. This regenerates the film, transcript, screenshots and sample PDF. The final decode checks 2,160 frames at 24 fps.",
      "",
    ].join("\n"),
  );
}
(async () => {
  const browser = await chromium.launch();
  try {
    await capture(browser);
    await render(browser);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
