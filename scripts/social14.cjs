// Render the share card from local assets and the recorded Java inputs.
const { chromium } = require("playwright");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const root = resolve(__dirname, "..");
const read = (name) => readFileSync(resolve(root, name));
const rebate = JSON.parse(read("evaluation/v12.11/rebate.json"));
const suite = read("evaluation/v12.11/rebate/RebateTest.java").toString();
const amounts = Array.from(suite.matchAll(/Rebate\.cents\((\d+)\)/g), (m) =>
  Number(m[1]),
);
const build = rebate.runs[1];
if (
  amounts.join() !== "104,106" ||
  rebate.purchaseCents !== 105 ||
  build.boundary !== "missing" ||
  build.passed !== 2 ||
  build.failed !== 0
) {
  throw Error("Revisit the preview with the current rebate evidence");
}
const logo = read("app/icon.svg").toString();
const font = read(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");

async function render() {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 640 },
      offline: true,
    });
    await page.setContent(`<!doctype html><html lang="en"><meta charset="utf-8">
<style>
@font-face{font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}
*{box-sizing:border-box}
body{margin:0;font-family:Inter;color:#effaf9;letter-spacing:-.03em;background:
radial-gradient(ellipse 55% 100% at 85% 7%,#124744,transparent),
linear-gradient(120deg,#0d2033,#0b1f2a 80%);height:640px;padding:61px 72px;display:flex;flex-direction:column;justify-content:space-between}
header,footer,main,section,div{display:flex;align-items:center}
header{gap:16px;font-size:30px;font-weight:660;letter-spacing:-1px}
svg{width:51px;height:51px}
main,footer{justify-content:space-between}
h1{font-size:88px;letter-spacing:-.063em;line-height:1.04;margin:0 0 23px;font-weight:705}
em{color:#71eed3;font-style:normal}
p{margin:0;font-size:26px;color:#c2d6da}
aside{background:#122f38;border:1px solid #3e6469;border-radius:24px;width:468px;box-shadow:0 22px 46px #00121a30;padding:29px}
section{justify-content:space-between;padding:0 5px 20px;font-size:20px;font-weight:665;letter-spacing:.065em;color:#c4dadd}
section b{color:#7de8cf;font-weight:560;letter-spacing:-.02em}
div{padding:15px 17px;line-height:1.22;font-size:29px;letter-spacing:-.03em;justify-content:space-between;font-weight:660;font-variant-numeric:tabular-nums}
span{font-size:23px;font-weight:545;letter-spacing:-.02em;color:#83edd1}
.gap{background:#ffce7210;color:#ffda8f;border:2px dashed #d8b674;border-radius:13px;margin:4px 0}
.gap span{color:inherit}
footer{border-top:1px solid #36505b;padding-top:27px;font-size:23px;font-weight:585;color:#c4d7dd}
footer b{color:#ebfffc;font-weight:630}
</style>
<header>${logo} Release Intelligence</header>
<main>
<article><h1>Would you<br><em>ship this build?</em></h1><p>A 10% rebate. A half-cent tie.</p></article>
<aside><section>REBATE-7 <b>2 passed</b></section>
<div>$1.04<span>✓ &nbsp; Pass</span></div>
<div class="gap">$1.05<span>Untested</span></div>
<div>$1.06<span>✓ &nbsp; Pass</span></div></aside>
</main>
<footer><b>Erdal Kilic</b>Java &nbsp; · &nbsp; PostgreSQL &nbsp; · &nbsp; Playwright &nbsp; · &nbsp; Local AI</footer></html>`);
    await page.evaluate(() => document.fonts.ready);
    if (
      !(await page.evaluate(
        () =>
          document.fonts.check("700 88px Inter") &&
          document.body.scrollWidth === 1280 &&
          document.body.scrollHeight === 640 &&
          document.querySelector("article").getBoundingClientRect().right + 30 <
            document.querySelector("aside").getBoundingClientRect().left,
      ))
    )
      throw Error("Unexpected card bounds or font");
    await page.screenshot({ path: resolve(root, "showcase/social-v14.png") });
  } finally {
    await browser.close();
  }
}
render().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
