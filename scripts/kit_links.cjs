// Walk the extracted document. Never follow a network URL.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { dirname, join, resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");

const start = resolve(process.argv[2]);
const file = pathToFileURL(start).href;
const pdf = new Map([
  ["release-review", ["Release-review.pdf", "Release-Intelligence-PR-9.pdf"]],
  ["portfolio", ["Portfolio.pdf", "Erdal-Kilic-Engineering-Portfolio.pdf"]],
]);
const routes = new Set(["home"]),
  edges = new Set(),
  external = new Set();
// Keep a disappearing entry point from quietly reducing the checked scope.
const required = `
  home case-review one-minute portfolio release-review system-trace compare race
  ai-challenge counsel model-test parcel effectiveness payment-focus engineering
  ai-evaluation regression-story proof-lab second-opinion model-study
  evidence-build evidence-assertion evidence-refund evidence-bill evidence-decision
  java java-baseline java-candidate java-control java-regression java-repair
  rebate rebate-baseline rebate-candidate rebate-control rebate-regression rebate-repair
  incident canary blind proofs systems dossier decision simulator impact challenge architecture report
`
  .trim()
  .split(/\s+/);
const found = new Set();

function validate(id, { href, target, rel, download }) {
  assert(href, "Missing href on " + id);
  if (/^#[a-z][a-z0-9-]*$/.test(href)) {
    assert(!target && !download, "Unexpected internal link behavior on " + id);
    routes.add(href.slice(1));
    edges.add(id + href);
  } else if (href.startsWith("data:")) {
    assert(pdf.has(id), "Unexpected download on " + id);
    const [fileName, expectedDownload] = pdf.get(id);
    const payload = readFileSync(join(dirname(start), fileName)).toString(
      "base64",
    );
    assert(
      href === "data:application/pdf;base64," + payload &&
        download === expectedDownload,
      "Incorrect PDF download on " + id,
    );
    found.add(id);
  } else {
    assert.match(
      href,
      /^https:\/\/github\.com\/kilicerdal\/[\w.-]+(?:\/[\w.-]+)*(?:\?query=branch%3Amain|#L\d+(?:-L\d+)?)?$/,
    );
    assert.equal(new URL(href).href, href);
    assert(
      target === "_blank" &&
        rel.includes("noopener") &&
        rel.includes("noreferrer") &&
        !download,
    );
    external.add(href);
  }
}

// Some anchors appear only after a decision or after switching records.
async function reveal(page, id, scan) {
  const press = (name) =>
    page.getByRole("button", { name, exact: true }).press("Enter");
  async function each(selector) {
    const select = page.locator(selector);
    for (const option of await select.locator("option").all()) {
      await select.selectOption(await option.getAttribute("value"));
      await scan();
    }
  }
  if (id === "case-review") {
    for (const [index, choice] of [1, 0, 2, 1, 1].entries()) {
      if (index === 2)
        for (let i = 0; i < 3; i++) await press("Advance transaction");
      await page.locator(".rv-option").nth(choice).press("Enter");
      await scan();
      await press(index === 4 ? "View my report" : "Next chapter");
    }
  } else if (id === "release-review") {
    for (const tab of await page.locator(".pub-steps button").all()) {
      await tab.press("Enter");
      await scan();
    }
    await each(".pub-select select");
  } else if (id === "engineering") {
    for (const name of ["Public pull requests", "Our own changes"]) {
      await press(name);
      await each(".pc-sheet select");
    }
  } else if (id === "system-trace") {
    await page.locator(".tr-track button").last().press("Enter");
    for (const tab of await page.locator(".tr-tabs button").all()) {
      await tab.press("Enter");
      await scan();
    }
  } else if (id === "ai-evaluation") await press("Confidence");
  else if (["java", "rebate"].includes(id)) await press("Hold for a test");
  else return;
  await scan();
}

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      offline: true,
      serviceWorkers: "block",
      reducedMotion: "reduce",
    });
    page.setDefaultTimeout(4000);
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.route(/^https?:/, (route) => {
      errors.push("Network request attempted");
      return route.abort();
    });
    // Set iteration includes new destinations discovered during the walk.
    for (const id of routes) {
      await page.goto(file + "#" + id);
      // Unknown hashes open Studio's default panel. Check the selected tab or
      // the exact visible section rather than just the address or a heading.
      await page
        .locator(
          `main[data-exercise="${id}"], main[data-incident="${id}"], main.studio nav a[aria-current="page"][href="#${id}"]`,
        )
        .filter({ visible: true })
        .waitFor();
      assert.equal(page.url(), file + "#" + id);
      async function scan() {
        const links = await page.locator("a").evaluateAll((nodes) =>
          nodes
            .filter((n) => !n.closest("[hidden]"))
            .map((a) => ({
              href: a.getAttribute("href"),
              target: a.target,
              rel: [...a.relList],
              download: a.download,
            })),
        );
        assert(links.length, "Dead end at " + id);
        for (const link of links) validate(id, link);
      }
      await scan();
      await reveal(page, id, scan);
    }
    assert.deepEqual(errors, []);
    for (const id of required)
      assert(routes.has(id), "Unreachable destination #" + id);
    assert(
      found.size === pdf.size && external.size,
      "Missing download or source links",
    );
    console.log(
      "Kit links ·",
      routes.size,
      "destinations ·",
      edges.size,
      "internal links ·",
      external.size,
      "GitHub URLs checked for syntax only · PDF bytes match",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
