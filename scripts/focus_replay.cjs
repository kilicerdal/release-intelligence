// Reintroduce only the former route-focus timing in a private build. All
// payment, rendering and retry logic comes from the current Studio sources.
const { webkit, chromium, expect } = require("@playwright/test");
const { build } = require("esbuild");
const { strict: assert } = require("node:assert");
const { mkdtempSync, readFileSync, writeFileSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { createHash } = require("node:crypto");
const root = resolve(__dirname, "..");
const source = "app/studio/Studio.tsx";
const record = join(root, "evaluation/launch/payment-focus.json");
const read = (file) =>
  readFileSync(join(root, file), "utf8").replaceAll("\r\n", "\n");
const digest = (text) => createHash("sha256").update(text).digest("hex");
const url = (file) => pathToFileURL(file).href;
const steps = [
  "flushSync(sync);",
  "panel.current?.focus({ preventScroll: true });",
  "window.scrollTo(0, 0);",
];
function delayed(code) {
  const fixed = steps.join("\n      ");
  const former = [
    "sync();",
    "window.requestAnimationFrame(() => {",
    ...steps.slice(1).map((s) => "  " + s),
    "});",
  ].join("\n      ");
  assert.equal(
    code.split(fixed).length,
    2,
    "Inspect the route focus implementation before replaying this study",
  );
  return code.replace(fixed, former);
}
async function bundle(code, file) {
  let loads = 0;
  const result = await build({
    absWorkingDir: root,
    stdin: {
      contents:
        'import {createRoot} from "react-dom/client"; import {Studio} from "./app/studio/Studio"; createRoot(document.getElementById("root")).render(<Studio offline />);',
      resolveDir: root,
      loader: "tsx",
    },
    plugins: [
      {
        name: "studio-source",
        setup(builder) {
          builder.onLoad({ filter: /[\\/]studio[\\/]Studio\.tsx$/ }, (args) => {
            assert.equal(args.path, join(root, source));
            loads++;
            return { contents: code, loader: "tsx" };
          });
        },
      },
    ],
    bundle: true,
    platform: "browser",
    target: "es2020",
    jsx: "automatic",
    minify: true,
    write: false,
    preserveSymlinks: true,
    define: { "process.env.NODE_ENV": '"production"' },
  });
  assert.equal(loads, 1, "Expected a single Studio entry point");
  const js = result.outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
  writeFileSync(
    file,
    '<!doctype html><html lang="en"><meta charset="utf-8"><style>' +
      read("app/studio/studio.css") +
      '</style><div id="root"></div><script>' +
      js +
      "</script></html>",
    { flag: "wx" },
  );
}
async function isolatedPage(browser, fn) {
  const page = await browser.newPage({
    reducedMotion: "reduce",
    locale: "en-US",
  });
  const errors = [];
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route(/^https?:/, (r) => {
    errors.push("Unexpected request");
    return r.abort();
  });
  try {
    const result = await fn(page);
    assert.deepEqual(errors, []);
    return result;
  } finally {
    await page.close();
  }
}
async function observe(page, file) {
  await page.goto(url(file) + "#decision");
  const button = (name) => page.getByRole("button", { name, exact: true });
  await button("Investigate first").click();
  await button("Run the replay").waitFor();
  const observation = await page.evaluate(async () => {
    const frames = [];
    const original = window.requestAnimationFrame;
    const log = [];
    const capture = (e) => {
      if (e.target.matches(".st-content")) log.push("panel");
      if (e.target.matches(".st-inputs input")) log.push("payment");
    };
    document.addEventListener("focusin", capture);
    let timer, observer;
    try {
      // Hold the pending frame until the earliest possible edit in the mounted form.
      window.requestAnimationFrame = (fn) => frames.push(fn);
      const mounted = new Promise((resolve, reject) => {
        timer = setTimeout(
          () => reject(Error("Payment input did not mount")),
          5000,
        );
        observer = new MutationObserver(() => {
          const field = document.querySelector(".st-inputs input");
          if (field) {
            observer.disconnect();
            field.focus();
            field.select();
            resolve(field);
          }
        });
        observer.observe(document.body, { childList: true, subtree: true });
      });
      document.querySelector('.st-nav a[href="#simulator"]').click();
      const input = await mounted;
      window.requestAnimationFrame = original;
      for (const callback of frames) callback(performance.now());
      return { focus: log, ready: input === document.activeElement };
    } finally {
      window.requestAnimationFrame = original;
      clearTimeout(timer);
      observer?.disconnect();
      document.removeEventListener("focusin", capture);
    }
  });
  const payment = page.getByLabel("Payment in USD");
  assert.equal(await payment.inputValue(), "25.00");
  await page.keyboard.insertText("333.33");
  const input = await payment.inputValue();
  await page.getByLabel("Lost confirmations").selectOption("3");
  assert.equal(await payment.inputValue(), input);
  const rows = [];
  for (let i = 1; i <= 4; i++) {
    await button("Request " + i).click();
    const row = page.locator(".st-comparison > div").first();
    rows.push({
      balance: await row.locator(".st-amount").innerText(),
      status: (await row.locator(".st-row span").innerText()).split(" · ")[0],
    });
  }
  return {
    ...observation,
    input,
    rows,
    settled: await page.locator(".st-amount").last().innerText(),
  };
}
async function replay() {
  const scratch = mkdtempSync(join(tmpdir(), "ri-focus-"));
  try {
    const studio = read(source);
    const report = {
      engine: "webkit",
      source: digest(studio),
      model: digest(read("app/studio/model.ts")),
      simulator: digest(read("app/studio/Simulator.tsx")),
    };
    const browser = await webkit.launch();
    try {
      for (const [name, code] of [
        ["before", delayed(studio)],
        ["after", studio],
      ]) {
        const file = join(scratch, name + ".html");
        await bundle(code, file);
        report[name] = await isolatedPage(browser, (page) =>
          observe(page, file),
        );
      }
      const portable = await isolatedPage(browser, (page) =>
        observe(page, join(root, "demo/interactive/index.html")),
      );
      assert.deepEqual(
        portable,
        report.after,
        "The packaged simulator differs from Studio",
      );
    } finally {
      await browser.close();
    }
    return report;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}
// Recompute the expected debits independently of Studio and the recording.
function checkOutcome(observations) {
  for (const phase of ["before", "after"]) {
    const run = observations[phase],
      corrected = phase === "after";
    const cents = corrected ? 33333 : 2500;
    const money = (amount) => "$" + (amount / 100).toFixed(2);
    assert.equal(run.ready, corrected);
    assert.deepEqual(
      run.focus,
      corrected ? ["panel", "payment"] : ["payment", "panel"],
    );
    assert.equal(run.input, (cents / 100).toFixed(2));
    assert.equal(run.settled, money(100000 - cents));
    assert.equal(run.rows.length, 4);
    for (let attempt = 1; attempt <= 4; attempt++) {
      const blocked = attempt * cents > 100000;
      const debits = blocked ? attempt - 1 : attempt;
      assert.deepEqual(run.rows[attempt - 1], {
        balance: money(100000 - cents * debits),
        status: blocked ? "409" : attempt < 4 ? "504" : "200",
      });
    }
  }
}

async function checkUi(page, current) {
  const file = url(join(root, "demo/interactive/index.html"));
  await page.goto(file + "#engineering");
  const press = (name) =>
    page.getByRole("button", { name, exact: true }).press("Enter");
  await press("Our own changes");
  const portfolio = JSON.parse(read("evaluation/launch/portfolio.json"));
  await expect(page.locator(".pc-gaps")).toHaveText(portfolio.summary);
  for (const [i, pr] of portfolio.reviews.entries()) {
    await page.locator("main select").selectOption(String(i));
    const expected = pr.missing.includes("runtime::image")
      ? "BLOCK · Merge run and hosted image check needed"
      : "REVIEW · Merge run needed";
    await expect(page.locator(".pc-signal strong")).toHaveText(expected);
  }
  await page.locator('main a[href="#payment-focus"]').press("Enter");
  const main = page.locator('main[data-exercise="payment-focus"]');
  await expect(main).toBeFocused();
  await page.addScriptTag({
    content: readFileSync(require.resolve("axe-core/axe.min.js"), "utf8"),
  });
  for (const width of [320, 390, 1360]) {
    await page.setViewportSize({ width, height: 844 });
    for (const theme of ["light", "dark"]) {
      if ((await page.locator("html").getAttribute("data-theme")) !== theme)
        await page.locator(".st-static button").click();
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      await press("Start with request 1");
      for (let i = 0; i < 4; i++) {
        if (i) await press("Next request");
        const rows = [current.before, current.after].map((r) => r.rows[i]);
        await expect(main.locator(".pfocus-value")).toHaveText([
          ...rows.map((r) => r.balance),
          current.after.settled,
        ]);
        await expect(main.locator(".pfocus-status b")).toHaveText([
          ...rows.map((r) => r.status),
          i === 3 ? "200" : "504",
        ]);
        await expect(main.locator(".pfocus-count")).toHaveText(
          [i + 1, Math.min(i + 1, 3), 1].map((n) =>
            n === 1 ? "1 debit" : n + " debits",
          ),
        );
      }
      await main.locator("summary").press("Enter");
      await expect(main.locator(".pc-hash")).toContainText(
        "node scripts/focus_replay.cjs",
      );
      const { overflow, violations } = await page.evaluate(async () => {
        await document.fonts.ready;
        return {
          overflow: document.documentElement.scrollWidth > innerWidth,
          violations: (await window.axe.run()).violations.map((v) => [
            v.id,
            v.nodes[0].target,
            v.nodes[0].failureSummary,
          ]),
        };
      });
      assert.deepEqual(violations, []);
      assert.equal(overflow, false);
      await main.locator("summary").press("Enter");
    }
  }
  await main.locator('a[href="#regression-story"]').press("Enter");
  await page
    .locator('main[data-exercise="regression-story"] a[href="#payment-focus"]')
    .press("Enter");
  await expect(main).toBeFocused();
  await main.locator('a[href="#simulator"]').press("Enter");
  await expect(page.getByLabel("Payment in USD")).toBeVisible();
}
async function main() {
  const current = await replay();
  checkOutcome(current);
  if (process.argv.includes("--observe")) {
    console.log(JSON.stringify(current, null, 2));
    return;
  }
  const expected = JSON.parse(readFileSync(record, "utf8"));
  assert.deepEqual(
    current,
    expected,
    "WebKit focus replay differs from the recorded observations",
  );
  console.log(
    "WebKit · four requests per variant · recorded focus, amount, status and balances verified",
  );
  const browser = await chromium.launch();
  try {
    await isolatedPage(browser, (page) => checkUi(page, current));
    console.log(
      "Chromium · 8 PR decisions · 3 widths × 2 themes · offline replay and accessibility verified",
    );
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
