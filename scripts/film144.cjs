// Silent 2-minute walkthrough. Recreate the graphics and observed UI locally.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const {
  readFileSync,
  writeFileSync,
  mkdirSync,
  copyFileSync,
} = require("node:fs");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
process.chdir(resolve(__dirname, ".."));
const here = ".local/film144",
  target = "showcase/Release-Intelligence-v14.4";
const read = (p) => readFileSync(p, "utf8");
const data = (p) => JSON.parse(read("evaluation/" + p + ".json"));
const [, green, , failure, repair] = data("v12.11/rebate").runs;
const parcel = data("v14/java/parcel");
const races = data("v14/race");
const early = data("v14/calibration");
const fresh = data("v14.3/report").summary;
const { qwen, agreement, control } = fresh.methods;
const cents = failure.assertion;
assert.equal(green.revision, failure.revision);
assert.equal(failure.testSourceSha256, repair.testSourceSha256);
assert.deepEqual(
  [green.passed, green.boundary, cents.expected, cents.actual, repair.passed],
  [2, "missing", 11, 10, 3],
);
assert.equal(data("v13.3/strength").cases["REBATE-7"].sweep.candidate, 500);
assert.deepEqual(
  [
    parcel.builds.masked.passed,
    parcel.additional.grams,
    parcel.additional.expected,
    parcel.additional.actual,
  ],
  [3, 501, 800, 500],
);
assert.deepEqual(
  races
    .filter((r) => r.first === "Wallet" && r.schedule === "wait")
    .map((r) => r.final.remaining),
  [-1000, 4000],
);
assert.equal(races.find((r) => r.victim).sqlstate, "40P01");
const parking = early.rows.find((r) => r.id === "P11");
assert.deepEqual(
  [parking.program, parking.test, parking.expected],
  [234, 234, 230],
);
assert.ok(
  Object.values(parking.replies).every(
    (r) => r.action === "PASS" && r.confidence === 100,
  ),
);
assert.equal(fresh.size, 120);
assert.equal(qwen.falsePass, 18);
assert.equal(
  data("v14.3/report").rows.filter(
    (r) =>
      r.qwen === "PASS" &&
      r.answer === "HOLD" &&
      r.confidence === 100 &&
      r.agreement === "PASS",
  ).length,
  18,
);
const scenes = [
  [
    "The release question",
    "Would you ship this build?",
    "A customer spends $1.05. Two green tests miss the exact price that changes a rebate.",
    "Purchase · 10% rebate",
    [
      ["$1.04", "Pass", "ok"],
      ["$1.05", "Untested", "warn"],
      ["$1.06", "Pass", "ok"],
    ],
  ],
  [
    "01   /   Git",
    "A rounding rule changed.",
    "The contract rounds half a cent up. The proposed code rounds to the nearest even cent.",
    "Rebate.java · " + green.revision.slice(0, 8),
    [
      ["Purchase", "$1.05"],
      ["10% rebate", "10.5¢"],
      ["Half even", "10¢", "bad"],
      ["Half up", "11¢", "ok"],
    ],
  ],
  [
    "02   /   JUnit",
    "A passing test checked nothing.",
    "I ran a third test that printed the result without checking it. The receipt shows the wrong amount.",
    "Assertion removed",
    [
      ["Tests passed", "3 of 3", "ok"],
      ["Observed", "10¢", "bad"],
      ["Expected", "11¢"],
      ["Assertion", "Missing", "warn"],
    ],
  ],
  [
    "03   /   Architecture",
    "Trace the same revision.",
    "In the architecture view, add the assertion. The program stays fixed while the suite exposes the defect.",
    "Recorded build · Add the assertion",
    "trace",
  ],
  [
    "04   /   Repair",
    "Keep the test. Fix the code.",
    "The same assertion passes on the original, fails on the change and passes after repair. I also checked 10,001 purchase amounts.",
    "Incorrect rebates · $0 to $100",
    [
      ["Original", "0", "ok"],
      ["Proposed", "500", "bad"],
      ["Repaired", "0", "ok"],
    ],
  ],
  [
    "05   /   Evidence",
    "Can you trust the report?",
    "A contradictory test count or an unreadable screenshot leaves the reviewer without dependable evidence.",
    "Evidence intake · Examples",
    [
      ["Consistent results", "Accept", "ok"],
      ["Conflicting counts", "Reject", "bad"],
      ["PNG header only", "Reject", "bad"],
    ],
  ],
  [
    "06   /   Parcel pricing",
    "Both builds passed.",
    "At 500 grams, the price and the test expectation moved together. Cross the programs and tests to expose a $3 overcharge.",
    "Program × test suite",
    [
      ["Original × original", "3 / 3", "ok"],
      ["Original × edited", "2 / 3", "bad"],
      ["Changed × original", "2 / 3", "bad"],
      ["Changed × edited", "3 / 3", "ok"],
    ],
  ],
  [
    "07   /   Boundary",
    "The first fix went too far.",
    "Adding 501 grams to the suite exposed a new undercharge. One gram changed the release decision.",
    "501 grams · Same program",
    [
      ["Required", "$8.00"],
      ["Observed", "$5.00", "bad"],
      ["Shortfall", "$3.00", "bad"],
    ],
  ],
  [
    "08   /   PostgreSQL",
    "Two refunds. One payment.",
    "Wallet takes $60. Portal waits, then takes $50 using its earlier approval. The lock alone cannot protect the balance.",
    "Recorded transactions · Wallet first",
    [
      ["Opening balance", "$100"],
      ["Wallet writes", "$40 left"],
      ["Portal resumes", "−$10 left", "bad"],
    ],
  ],
  [
    "09   /   Recovery",
    "Check the balance at write time.",
    "A guarded update refuses the overpayment. Roll back Wallet instead and Portal can take its full $50.",
    "Compare final balances",
    [
      ["Original update", "−$10", "bad"],
      ["Guarded update", "$40", "ok"],
      ["Wallet rolls back", "$50", "ok"],
    ],
  ],
  [
    "10   /   Local AI",
    "Three confident mistakes.",
    "On one parking receipt the program and test agreed. Qwen approved the wrong charge in all three prompts with 100% confidence.",
    "P11 · 84 minutes",
    [
      ["Program and test", "$2.34", "bad"],
      ["15 minutes free", "69 min billed"],
      ["5 periods × 46¢", "$2.30", "ok"],
    ],
  ],
  [
    "11   /   Blind evaluation",
    "Freeze the answers first.",
    "I kept the scoring key out of the prompts and retained each first reply. This separate study used four synthetic billing rules.",
    "120 new receipts · Correct decisions",
    [
      ["Program equals test", agreement.correct + "/120"],
      ["Qwen 3.5 27B", qwen.correct + "/120"],
      ["Rule calculation", control.correct + "/120", "ok"],
    ],
  ],
  [
    "12   /   Decision errors",
    "Which mistakes matter?",
    "All 18 errors were unsafe approvals at 100% stated confidence. In each, the program and the test shared the same error.",
    "Qwen · 120 synthetic receipts",
    [
      ["Unsafe approvals", qwen.falsePass, "bad"],
      ["Unnecessary holds", qwen.falseHold, "warn"],
      ["Invalid replies", qwen.invalid],
      ["Correct decisions", qwen.correct],
    ],
  ],
  [
    "13   /   Your turn",
    "Make five release decisions.",
    "Try the workshop. Review a missing check, a blocked writer and a proposed AI test. Keep your first choices when you retry.",
    "Five-minute release review",
    "workshop",
  ],
  [
    "14   /   Release owner",
    "What would change your call?",
    "Print your reasoning. Name the missing evidence and the check that would change your decision. The release owner makes the call.",
    "Release Intelligence · v14.4",
    [
      ["Change", "Trace it"],
      ["Risk", "Test it"],
      ["Decision", "Defend it", "ok"],
    ],
  ],
];
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const logo = read("app/icon.svg");
const format = (t) => String(t).padStart(2, "0");
const stamp = (s) => format(Math.floor(s / 60)) + ":" + format(s % 60);
function render(i, captures) {
  const [part, title, caption, topic, rows] = scenes[i];
  const panel =
    typeof rows === "string"
      ? `<img alt="" src="data:image/png;base64,${captures[rows]}">`
      : rows
          .map(
            ([text, value, tone]) =>
              `<div class="line"><span>${text}</span><b class="${tone || ""}">${value}</b></div>`,
          )
          .join("");
  return `<!doctype html><html><meta charset="utf-8"><style>
 @font-face{font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}
 *{box-sizing:border-box}body{margin:0;font:500 40px/1.36 Inter,sans-serif;color:#f4fafb;font-variant-numeric:tabular-nums;letter-spacing:-.03em}
 main{height:1080px;width:1920px;display:grid;grid-template-rows:100px 1fr 100px;padding:56px 100px 44px;background:radial-gradient(ellipse 65% 115% at 97% 0%,#154b50,transparent),linear-gradient(130deg,#0c1c2d,#0c2935)}
 main.paper{background:radial-gradient(ellipse 60% 110% at 90% 0%,#d2f3eb,transparent),#f1f6f9;color:#0c2c40}
 header,footer,.brand,.line,nav{display:flex;justify-content:space-between;align-items:center}
 .brand{font-weight:725;font-size:37px;gap:16px}
 svg{height:61px;width:61px}
 header{border-bottom:2px solid #91afb461;padding-bottom:25px}
 small{font-size:27px;letter-spacing:.07em;color:#87e6d1;font-weight:680;text-transform:uppercase}
 .paper small{color:#00685e}
 section{display:grid;grid-template-columns:770px 1fr;gap:76px;align-items:center}
 h1{font-size:94px;font-weight:740;letter-spacing:-.064em;line-height:1.04;margin:26px 0 30px;text-wrap:balance}
 p{margin:0;font-size:39px;line-height:1.38;letter-spacing:-.025em;color:#c2d7df;text-wrap:pretty}
 .paper p{color:#36536a}
 aside{padding:46px 48px 26px;background:#133543;border:2px solid #43707a;border-radius:32px;box-shadow:0 24px 55px #031b2921}
 .paper aside{background:white;border-color:#ccdde4}
 aside small{display:block;font-size:25px;margin-bottom:30px}
 .line{padding:32px 0;border-top:2px solid #92b3bf51;font-size:38px}
 b{font-weight:715}.ok{color:#84ecd0}.bad{color:#ffa997}.warn{color:#ffda91}
 .paper .bad{color:#a0382d}.paper .ok{color:#006659}.paper .warn{color:#894812}
 aside.screen{padding:25px 24px 24px;background:#f1f6f9;border-color:#b8d8df}
 aside.screen small{color:#155061;margin:4px 8px 22px}
 img{display:block;width:100%;border-radius:18px;max-height:570px;object-fit:contain}
 footer{border-top:2px solid #91afb461;font-size:30px;letter-spacing:-.02em;padding-top:16px}
 nav{gap:9px}i{width:40px;height:9px;border-radius:8px;background:#69919d55}i.on{background:#40bfa8}.paper i.on{background:#007565}
 </style><main class="${[2, 3, 6, 7, 10, 11, 12].includes(i) ? "paper" : ""}">
 <header><div class="brand">${logo} Release Intelligence</div><small>v14.4 &nbsp; / &nbsp; Synthetic examples</small></header>
 <section><article><small>${part}</small><h1>${title}</h1><p>${caption}</p></article>
 <aside class="${typeof rows === "string" ? "screen" : ""}"><small>${topic}</small>${panel}</aside></section>
 <footer><span>Erdal Kilic &nbsp; · &nbsp; SDET</span><nav>${scenes.map((_, n) => `<i class="${n <= i ? "on" : ""}"></i>`).join("")}</nav><span>${stamp(8 * i)} &nbsp; / &nbsp; 02:00</span></footer></main></html>`;
}

async function run() {
  const proof = process.argv.includes("--proof");
  mkdirSync(here, { recursive: true });
  const browser = await chromium.launch();
  const frame = (n) => here + "/" + String(n).padStart(4, "0") + ".jpg";
  let transcript =
    "# Release Intelligence · Would you ship this build?\n\n[Watch the film](Release-Intelligence-v14.4.mp4) · 02:00 · Silent · Synthetic cases · [Evidence](../docs/V144.md)\n";
  try {
    const ui = await browser.newPage({
      viewport: { width: 1024, height: 920 },
      offline: true,
      reducedMotion: "reduce",
    });
    const url = pathToFileURL(resolve("demo/interactive/index.html")).href;
    await ui.goto(url + "#system-trace");
    await ui
      .getByRole("button", { name: "Add the assertion", exact: true })
      .click({ timeout: 5000 });
    await ui.getByRole("button", { name: /3 · Validate/ }).click();
    await ui.evaluate(() => document.fonts.ready);
    const rect = await ui.evaluate(() => {
      const a = document.querySelector(".tr-track").getBoundingClientRect(),
        b = document.querySelector(".tr-detail").getBoundingClientRect();
      return {
        x: a.left - 6,
        y: a.top - 6,
        width: a.width + 12,
        height: b.bottom - a.top + 12,
      };
    });
    const trace = (await ui.screenshot({ clip: rect })).toString("base64");
    await ui.goto(url + "#case-review");
    const workshop = (
      await ui.locator("main .rv-chapter").screenshot({ timeout: 8000 })
    ).toString("base64");
    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
      offline: true,
    });
    for (const [i, [, title, caption, topic, rows]] of scenes.entries()) {
      await page.setContent(render(i, { trace, workshop }));
      await page.evaluate(() => document.fonts.ready);
      const good = await page.evaluate(
        () =>
          [...document.querySelectorAll("article,aside")].every(
            (x) =>
              x.getBoundingClientRect().top > 176 &&
              x.getBoundingClientRect().bottom < 918 &&
              x.scrollWidth <= x.clientWidth + 2,
          ) && [...document.images].every((x) => x.naturalWidth > 0),
      );
      assert.ok(good, "Unexpected bounds at " + title);
      await page.screenshot({
        path: here + "/scene-" + format(i + 1) + ".png",
      });
      const detail =
        typeof rows === "string"
          ? rows === "trace"
            ? "The architecture panel shows a failed rounding check with 11 cents expected and 10 cents observed."
            : "The workshop opens with a choice between shipping the change and holding it for a tie case."
          : topic +
            ". " +
            rows.map(([label, value]) => label + " · " + value).join(". ") +
            ".";
      transcript +=
        "\n## " +
        stamp(i * 8) +
        " · " +
        title +
        "\n\n" +
        caption +
        "\n\n" +
        detail +
        "\n";
      if (proof) continue;
      // Animate the data and code labels separately. Leave six seconds to read each result.
      const count = i === 0 ? 1 : 25,
        start = i * 192;
      for (let f = 0; f < count; f++) {
        if (i !== 0)
          await page.evaluate((t) => {
            document
              .querySelectorAll("article,aside,.line,img")
              .forEach((node, n) => {
                const pos = Math.min(1, Math.max(0, (t - n * 2) / 14)),
                  easing = 1 - (1 - pos) ** 3;
                node.style.transform =
                  "translateY(" + (1 - easing) * (n === 0 ? 19 : 28) + "px)";
                node.style.opacity = String(0.02 + 0.98 * easing);
              });
          }, f);
        await page.screenshot({
          path: frame(start + f),
          type: "jpeg",
          quality: 97,
        });
      }
      for (let f = count; f < 192; f++)
        copyFileSync(frame(start + count - 1), frame(start + f));
      console.log(stamp(i * 8), title);
    }
  } finally {
    await browser.close();
  }
  if (proof) return;
  writeFileSync(target + ".md", transcript);
  const exe = execFileSync(
    ".venv/bin/python",
    ["-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
    { encoding: "utf8" },
  ).trim();
  const ff = (...opts) =>
    execFileSync(
      exe,
      ["-nostdin", "-loglevel", "error", "-xerror", "-y", ...opts],
      { stdio: "inherit" },
    );
  ff(
    "-framerate",
    "24",
    "-i",
    here + "/%04d.jpg",
    "-frames:v",
    "2880",
    "-an",
    "-pix_fmt",
    "yuv420p",
    "-vcodec",
    "libx264",
    "-preset",
    "fast",
    "-crf",
    "16",
    "-threads",
    "4",
    "-movflags",
    "+faststart",
    target + ".mp4",
  );
  ff(
    "-i",
    target + ".mp4",
    "-progress",
    here + "/decode.txt",
    "-f",
    "null",
    "-",
  );
  assert.match(read(here + "/decode.txt"), /^frame=2880$/m);
  console.log("Verified 2,880 frames at 24 fps.");
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
