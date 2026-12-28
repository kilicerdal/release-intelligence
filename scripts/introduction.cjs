/* Render the 30-second, silent review from verified JUnit records. No server needed. */
const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const { readFileSync, writeFileSync, mkdirSync } = require("node:fs");
const assert = require("node:assert/strict");
const loan = require("../evaluation/v12.11/regression.json");
const rebate = require("../evaluation/v12.11/rebate.json");
const file = "showcase/Release-Intelligence-v13-intro";
const out = ".local/introduction13";
const cssFont = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const mark = readFileSync("app/icon.svg", "utf8");
const size = { width: 1920, height: 1080 };
const fps = 24;
const escape = (text) =>
  String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
const trace = (report) => {
  const [baseline, green, before, failed, fixed] = report.runs;
  assert.deepEqual(
    report.runs.map((r) => r.id),
    ["baseline", "candidate", "control", "regression", "repair"],
  );
  assert.deepEqual(
    report.runs.map((r) => [r.passed, r.failed]),
    [
      [2, 0],
      [2, 0],
      [3, 0],
      [2, 1],
      [3, 0],
    ],
  );
  assert.equal(before.revision, baseline.revision);
  assert.equal(failed.revision, green.revision);
  assert.equal(before.testSourceSha256, failed.testSourceSha256);
  assert.equal(fixed.testSourceSha256, failed.testSourceSha256);
  assert.equal(green.boundary, "missing");
  assert.equal(green.decision, "BLOCK");
  assert.equal(failed.assertion.test, report.test);
  assert.deepEqual(before.assertion, fixed.assertion);
  return { green, before, failed, fixed };
};
const { green, before, failed, fixed } = trace(loan);
const cents = trace(rebate);
assert.equal(loan.due, "2028-02-29");
assert.deepEqual(
  [failed.assertion.expected, failed.assertion.actual],
  [false, true],
);
assert.deepEqual(
  [
    rebate.purchaseCents,
    cents.failed.assertion.expected,
    cents.failed.assertion.actual,
  ],
  [105, 11, 10],
);
const style = `
@font-face{font-family:Inter;src:url(data:font/woff2;base64,${cssFont})}
*{box-sizing:border-box}
body{margin:0;background:#071d2a;font-family:Inter,sans-serif;font-feature-settings:"tnum";color:#f4fbff}
main{position:relative;width:1920px;height:1080px;overflow:hidden;padding:72px 108px;background:radial-gradient(ellipse at 87% 38%,#15465a,transparent 61%),linear-gradient(112deg,#071d2a,#0c2637)}
main:before{content:"";position:absolute;inset:0;opacity:.55;background-image:radial-gradient(#89e7dc54 1.4px,transparent 1.4px);background-size:31px 31px;mask-image:linear-gradient(90deg,transparent 30%,#000)}
header,.brand,footer,.row{display:flex;justify-content:space-between;align-items:center}
header,section,footer{position:relative}
.brand{font-size:39px;font-weight:740;letter-spacing:-1.65px;gap:20px}
.brand svg{width:65px;height:65px;background:#f8ffff;padding:7px;border-radius:17px}
small,aside,label{display:block;font-size:25px;letter-spacing:3px;font-weight:690;text-transform:uppercase;color:#a0c8d6}
small{color:#86ebd8}
section{display:grid;grid-template-columns: 1fr 835px;align-items:center;gap:39px;height:760px}
h1,h2,h3,p{margin:0}
h1{padding-bottom:12px;font-size:106px;letter-spacing:-5.9px;line-height:1.025;font-weight:730;margin:34px 0}
em{font-style:normal;color:#85edda}
p{font-weight:480;letter-spacing:-1.2px;font-size:40px;line-height:1.35;color:#cbe0eb;max-width:755px}
aside{font-size:27px;letter-spacing:3.6px}
article{display:flex;flex-direction:column;gap:20px;padding:43px;background:linear-gradient(130deg,#173e52,#0c2e41);border:2px solid #416476;border-radius:38px;box-shadow:0 35px 70px #04121e45}
h2{font-size:50px;font-weight:670;letter-spacing:-1.8px}
.row{background:#0a2434;border:1px solid #395d70;border-radius:20px;padding:29px 31px;min-height:105px;font-size:35px;letter-spacing:-1px;font-weight:590}
.row b,.result{color:#88edd6}
.row.bad b,.result.bad{color:#ffb894}
.row.warn b{color:#ffda97}
h3{font-size:114px;letter-spacing:-5px;margin:10px 0;line-height:1.05}
.result{display:flex;align-items:center;gap:18px;font-weight:720;font-size:36px}
.result svg{width:48px;height:48px}
label{margin-bottom:12px}
.deck{display:flex;gap:18px}
.day{border-radius:21px;border:2px solid #43677a;background:#0a293b;flex:1;text-align:center;padding:36px 0;color:#82e5d1;font-size:30px;font-weight:590}
.day b{display:block;font-size:86px;line-height:1.12;margin-bottom:27px;font-weight:680;color:#f4fbff;letter-spacing:-4px}
.day.focus{background:#fff0d7;color:#774109;border-color:#ffd396}
.focus label,.focus b{color:#693909}
.note{color:#c8e3eb;font-size:30px;margin-top:12px;font-weight:520;letter-spacing:-.6px}
footer{font-size:30px;letter-spacing:-.6px;color:#c6e0eb;padding:38px 0 0;border-top:2px solid #44677b}
footer strong{font-weight:660;color:#f3faff}
i{display:inline-block;border-radius:20px;width:55px;height:6px;background:#476478;margin-left:10px}
i.active{background:#8bedd4}
main.cover{height:780px;padding:60px 99px}
.cover section{height:539px;grid-template-columns:1fr 750px}
.cover h1{font-size:116px;letter-spacing:-6px}
.cover footer{padding:0;border:0}
.cover p{font-size:37px;max-width:808px}
.cover .day{font-size:27px;padding:29px 0}
.cover article{padding:38px}
.cover .day b{font-size:76px}
.cover .note{font-size:28px}
`;
const line = (name, value, state = "") =>
  `<div class="row ${state}"><span>${escape(name)}</span><b>${escape(value)}</b></div>`;
const circle = (bad = false) =>
  `<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="4"><circle cx="24" cy="24" r="21"/><path d="${bad ? "M17 17l14 14m-14 0l14-14" : "M13 24l8 8 14-16"}"/></svg>`;
const dates = `<label>Return date · 2028</label><div class="deck">${[
  ["Feb", "28", "Passed"],
  ["Feb", "29", "Untested"],
  ["Mar", "01", "Passed"],
]
  .map(
    ([month, date, status], i) =>
      `<div class="day ${i === 1 ? "focus" : ""}"><label>${month}</label><b>${date}</b>${status}</div>`,
  )
  .join("")}</div><div class="note">The book was due on February 29.</div>`;
const stages = ["Original", "Change", "Repair"];
const rows = [before, failed, fixed]
  .map((r, i) =>
    line(
      stages[i],
      r.failed ? "2 passed · 1 failed" : "3 passed",
      r.failed ? "bad" : "",
    ),
  )
  .join("");
const scenes = [
  [
    "Release review",
    "Would you<br><em>ship it?</em>",
    "A one-line change passed every test in the build.",
    `<label>LOAN-14 · Maven</label><div class="result">${circle()} Build passed</div><h3>${green.passed} of 2</h3>${line("Before the due date", "Pass")}${line("After the due date", "Pass")}`,
    "Both tests passed for the changed Java code. A book could be returned before the due date, and a later return was overdue.",
  ],
  [
    "The missing check",
    "Who tested<br><em>the due date?</em>",
    "The policy allows returns through February 29.",
    dates,
    "The existing tests cover February 28 and March 1. The requirement map calls for a third check on February 29 itself.",
  ],
  [
    "Customer impact",
    "On time.<br><em>Marked late.</em>",
    "A test generated from the policy exposed the wrong result.",
    `<label>February 29 · Same revision</label><div class="result bad">${circle(true)} Due date test failed</div>${line("Expected", "On time")}${line("Observed", "Overdue", "bad")}<div class="note">${escape(failed.assertion.test.split("::")[1])} · JUnit</div>`,
    "On the same Git revision, the generated test expected overdue to be false. The application returned true. The same defect appeared on ordinary due dates.",
  ],
  [
    "Evidence of repair",
    "One test.<br><em>Three builds.</em>",
    "Only the changed version failed. The repair restored the rule.",
    `<label>LOAN-14 · Identical tests</label>${rows}<div class="note">The test source matched across all three builds.</div>`,
    "The expanded suite passed on the original implementation, failed on the change and passed after the repair. All three ran the same test source.",
  ],
  [
    "A second case",
    "A rebate lost<br><em>one cent.</em>",
    "A 10% rebate on $1.05 must round up at half a cent.",
    `<label>REBATE-7 · Rounding</label><h3>10½¢</h3>${line("Required rebate", cents.failed.assertion.expected + "¢")}${line("Changed code", cents.failed.assertion.actual + "¢", "bad")}${line("Repair", cents.fixed.assertion.actual + "¢")}`,
    "Another green build returned 10 cents. The contract requires an 11-cent rebate. An independent test caught the shortfall and passed on the repair.",
  ],
  [
    "Release Intelligence",
    "Hold both<br><em>changes.</em>",
    "Review the repairs and confirm where the results came from.",
    `<label>Release decision</label>${line("Due date", "Blocked", "bad")}${line("Rebate", "Blocked", "bad")}${line("Both repairs", "Tests passed")}<div class="note">A person makes the release decision.</div>`,
    "Hold both defective candidates. The mapped checks pass on both repairs. A reviewer still needs to confirm the source of the evidence before deciding whether to release.",
  ],
];
const render = (scene, index, cover = false) => {
  const [tag, title, detail, board] = scene;
  return `<main class="${cover ? "cover" : ""}"><header><div class="brand">${mark}${cover ? "Erdal Kilic" : "Release Intelligence"}</div><small>${cover ? "Independent SDET project" : "Synthetic cases"} &nbsp; / &nbsp; v13.4</small></header><section><div class="story"><aside>${tag}</aside><h1>${title}</h1><p>${escape(detail)}</p></div><article>${board}</article></section><footer><span>${cover ? "<strong>Java</strong> &nbsp; / &nbsp; JUnit &nbsp; / &nbsp; PostgreSQL &nbsp; / &nbsp; Playwright &nbsp; / &nbsp; AI evaluation" : "<strong>Erdal Kilic</strong> &nbsp; / &nbsp; Independent SDET project"}</span><div>${cover ? "30-second introduction &nbsp; ↗" : scenes.map((_, i) => `<i class="${i <= index ? "active" : ""}"></i>`).join("")}</div></footer></main>`;
};
const frame = (n) => out + "/" + String(n).padStart(4, "0") + ".jpg";
async function run() {
  mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: size });
    await page.setContent(
      `<meta charset="utf-8"><style>${style}</style><body></body>`,
    );
    const paint = async (html) => {
      const bad = await page.evaluate(async (html) => {
        document.body.innerHTML = html;
        await document.fonts.ready;
        const rect = document.querySelector("main").getBoundingClientRect();
        return [
          ...document.querySelectorAll(
            "main,header,section,article,h1,p,footer,.row,.day",
          ),
        ]
          .filter(
            (el) =>
              el.scrollWidth > el.clientWidth + 1 ||
              el.scrollHeight > el.clientHeight + 1 ||
              el.getBoundingClientRect().bottom > rect.bottom ||
              el.getBoundingClientRect().right > rect.right,
          )
          .map((el) => [
            el.tagName,
            el.clientWidth,
            el.scrollWidth,
            el.clientHeight,
            el.scrollHeight,
            el.innerText.slice(0, 30),
          ]);
      }, html);
      assert.deepEqual(bad, []);
    };
    await paint(
      render(
        [
          "Would you ship a green build?",
          "Release<br><em>Intelligence</em>",
          "Know what changed. Know what was tested. Know what risk remains.",
          dates,
        ],
        0,
        true,
      ),
    );
    await page
      .locator("main")
      .screenshot({ path: "showcase/signature-v13.png" });
    let text =
      "# Release Intelligence · Would you ship it?\n\n[Watch the introduction](Release-Intelligence-v13-intro.mp4) · 00:30 · Silent · Synthetic cases · [Java evidence](../docs/REGRESSION129.md)\n\n";
    const preview = process.argv.includes("--proof");
    for (const [i, scene] of scenes.entries()) {
      await paint(render(scene, i));
      const at = "00:" + String(i * 5).padStart(2, "0");
      text += `## ${at} · ${scene[1].replace("<br>", " ").replace(/<\/?em>/g, "")}\n\n${scene[4]}\n\n`;
      await page.screenshot({ path: out + "/proof-" + i + ".png" });
      if (preview) continue;
      for (let f = 0; f < 5 * fps; f++) {
        const n = i * 5 * fps + f;
        if (i === 0 && f > 0) {
          writeFileSync(frame(n), readFileSync(frame(0)));
          continue;
        }
        if (f >= 23) {
          writeFileSync(frame(n), readFileSync(frame(i * 5 * fps + 22)));
          continue;
        }
        await page.evaluate(
          (f) => {
            // Timeline is stepped manually, independent of the speed of the renderer.
            const parts = [
              document.querySelector(".story"),
              document.querySelector("article"),
              ...document.querySelectorAll(".row,.day"),
            ];
            parts.forEach((node, j) => {
              const t = Math.min(1, Math.max(0, (f - j * 2) / 12));
              const k = 1 - (1 - t) ** 3;
              node.style.opacity = String(k);
              node.style.transform =
                "translateY(" + (1 - k) * (j < 2 ? 31 : 13) + "px)";
            });
          },
          i === 0 ? 22 : f,
        );
        await page.screenshot({ path: frame(n), type: "jpeg", quality: 96 });
      }
      console.log(at, scene[0]);
    }
    writeFileSync(file + ".md", text.trimEnd() + "\n");
    if (preview) return;
  } finally {
    await browser.close();
  }
  const exe = execFileSync(
    ".venv/bin/python",
    ["-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
    { encoding: "utf8" },
  ).trim();
  const encode = (...opts) =>
    execFileSync(
      exe,
      [
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-xerror",
        "-y",
        ...opts,
      ],
      { stdio: "inherit" },
    );
  const count = fps * 30;
  encode(
    "-framerate",
    "24",
    "-i",
    out + "/%04d.jpg",
    "-vf",
    "drawbox=w=iw:h=8:y=ih-8:c=0x224a5a:t=fill,format=yuv420p",
    "-frames:v",
    String(count),
    "-an",
    "-vcodec",
    "libx264",
    "-preset",
    "fast",
    "-crf",
    "15",
    "-threads",
    "4",
    "-movflags",
    "+faststart",
    file + ".mp4",
  );
  encode(
    "-i",
    file + ".mp4",
    "-progress",
    out + "/decode.txt",
    "-f",
    "null",
    "-",
  );
  assert.match(readFileSync(out + "/decode.txt", "utf8"), /^frame=720$/m);
  console.log("Verified 720 frames at 24 fps.");
}
run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
