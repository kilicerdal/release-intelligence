/* Verify the actual Pages response before allowing its scripts to execute. */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { appendFileSync, readFileSync, writeFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");

function deployment({
  GITHUB_REPOSITORY: repo,
  PAGE_URL: url,
  HTML_SHA256: digest,
}) {
  if (
    !/^[a-z0-9-]+\/[a-z0-9_-][a-z0-9_.-]*$/i.test(repo) ||
    !/^[a-f0-9]{64}$/.test(digest)
  )
    throw Error("Invalid review inputs");
  const [owner, project] = repo.split("/");
  const host = owner.toLowerCase() + ".github.io";
  const target =
    "https://" +
    host +
    "/" +
    (project.toLowerCase() === host ? "" : project + "/");
  if (url !== target) throw Error("Unexpected deployment address");
  return { url, digest };
}

async function load(route) {
  return route.fetch({
    maxRedirects: 0,
    timeout: 12000,
    headers: { "cache-control": "no-cache" },
  });
}

// Make a deliberate first mistake so a lost correction cannot look like success.
const decisions = [
  ["Green build", "Ship the change", "#evidence-build"],
  ["Assertion", "assertEquals(11, actual)", "#evidence-assertion"],
  ["Concurrency", "The balance reaches −$10.", "#evidence-refund"],
  ["AI review", "Expect $17.50", "#evidence-bill"],
  [
    "Decision",
    "Hold until the repair passes concurrent database checks",
    "#evidence-decision",
  ],
];
const correction = "Hold for a tie case";
const note = "Synthetic check of the refund limit.";

async function challenge(page, url) {
  const button = (name) => page.getByRole("button", { name, exact: true });
  const screen = page.locator('main[data-exercise="case-review"]');
  await screen.waitFor();
  assert.equal(page.url(), url + "#case-review");
  for (const [chapter, answer] of decisions) {
    if (chapter === "Concurrency")
      for (let step = 0; step < 3; step++)
        await button("Advance transaction").click();
    if (chapter === "Decision") await screen.getByRole("textbox").fill(note);
    await button(answer).click();
    await button(
      chapter === "Decision" ? "View my report" : "Next chapter",
    ).click();
  }
  await button("Retry Green build").click();
  await button(correction).click();
  await button("View my report").click();
  await button("Save my report").waitFor();
  await page.reload({ timeout: 16000 });
  assert.equal(page.url(), url + "#case-review");
  await screen
    .getByRole("heading", { name: "5 of 5 decisions supported" })
    .waitFor();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    button("Save my report").click(),
  ]);
  assert.equal(
    download.suggestedFilename(),
    "release-intelligence-practice.json",
  );
  const report = JSON.parse(readFileSync(await download.path(), "utf8"));
  assert.equal(report.format, "ri-practice-1");
  assert.equal(report.note, note);
  assert.equal(report.first, 4);
  assert.equal(report.current, 5);
  assert.deepEqual(
    report.rows.map(({ chapter, original, final, assessment, evidence }) => [
      chapter,
      original,
      final,
      assessment,
      evidence.offline,
    ]),
    decisions.map(([chapter, answer, route], i) => [
      chapter,
      answer,
      i ? answer : correction,
      i ? "Caught" : "Corrected",
      route,
    ]),
  );
}

async function highlights(page, url) {
  for (const id of [
    "one-minute",
    "portfolio",
    "payment-focus",
    "ai-evaluation",
    "release-review",
  ]) {
    await page.evaluate(() => {
      location.hash = "home";
    });
    const home = page.locator('main[data-exercise="home"]');
    await home
      .locator('a[href="#' + id + '"]')
      .first()
      .click();
    await page.locator('main[data-exercise="' + id + '"]').waitFor();
    assert.equal(page.url(), url + "#" + id);
  }
}

async function check(browser, { url, digest }, fetchPage = load) {
  const page = await browser.newPage({
    serviceWorkers: "block",
    reducedMotion: "reduce",
  });
  page.setDefaultTimeout(7000);
  let invalid = false;
  let documents = 0;
  page.on("pageerror", () => (invalid = true));
  try {
    await page.route("**/*", async (route) => {
      const req = route.request();
      try {
        if (
          req.method() !== "GET" ||
          req.url() !== url ||
          req.resourceType() !== "document"
        )
          throw Error("Unexpected request");
        const response = await fetchPage(route);
        assert.equal(response.status(), 200);
        const headers = response.headers();
        assert.match(headers["content-type"], /^text\/html\b/i);
        const body = await response.body();
        assert.equal(createHash("sha256").update(body).digest("hex"), digest);
        documents++;
        // Preserve site headers including CSP, but provide the already decoded bytes.
        delete headers["content-encoding"];
        delete headers["transfer-encoding"];
        delete headers["content-length"];
        await route.fulfill({ status: 200, headers, body });
      } catch {
        invalid = true;
        await route.abort().catch(() => {});
      }
    });
    await page.goto(url, { timeout: 16000 });
    await page
      .getByRole("link", {
        name: "Take the five-minute challenge",
        exact: true,
      })
      .click();
    await challenge(page, url);
    await page.evaluate(() => {
      location.hash = "simulator";
    });
    await page.getByRole("button", { name: "Request 2", exact: true }).click();
    await page
      .locator(".st-result")
      .filter({ hasText: "$25.00 missing" })
      .waitFor();
    await page.locator(".st-nav a[href='#report']").click();
    await page.locator(".st-report").filter({ hasText: "$950.00" }).waitFor();
    await page.reload({ timeout: 16000 });
    assert.equal(page.url(), url + "#report");
    await page.getByRole("button", { name: "Download PDF" }).waitFor();
    await highlights(page, url);
    // A link from GitHub must work without visiting home or restoring a draft.
    await page.goto("about:blank");
    const direct = url + "#release-review";
    await page.goto(direct, { timeout: 16000 });
    const review = page.locator('main[data-exercise="release-review"]');
    for (const reload of [false, true]) {
      if (reload) await page.reload({ timeout: 16000 });
      await review
        .getByRole("heading", {
          name: "Would I ship my own build?",
          exact: true,
        })
        .waitFor();
      await review
        .getByRole("link", { name: "Case study PDF", exact: true })
        .waitFor();
      assert.equal(page.url(), direct);
    }
    assert.equal(documents, 5);
    assert.equal(invalid, false);
  } finally {
    await page.close();
  }
}

async function retry(run, pause = delay, report = console.warn) {
  for (const [index, wait] of [0, 5000, 15000, 30000].entries()) {
    if (wait) await pause(wait);
    try {
      await run();
      return index + 1;
    } catch {
      report("Pages check failed on attempt " + (index + 1));
    }
  }
  throw Error(
    "The published tour could not be verified. Check the deployment before announcing it.",
  );
}

const {
  project,
  site,
  sha256,
  status,
  manifest,
  confirm,
  attachmentCount,
} = require("./release_readme.cjs");

// This command only updates the local copy after verifying the live digest.
// The Pages job remains read-only and never writes to the repository.
async function activateLink(
  browser,
  folder,
  fetchPage = load,
  publication = null,
) {
  const demo = resolve(folder, "demo/interactive/index.html");
  const file = resolve(folder, "README.md");
  const target = deployment({
    GITHUB_REPOSITORY: project,
    PAGE_URL: site,
    HTML_SHA256: sha256(readFileSync(demo)),
  });
  const original = readFileSync(file, "utf8");
  status(original);
  const label = "**[How I reviewed my own release · PR #9 →](";
  const pending = label + "docs/RELEASE_REVIEW.md)**";
  const active = label + site + "#release-review)**";
  assert.equal(
    original.split(label).length,
    2,
    "Expected one release review link",
  );
  assert(
    original.includes(pending) || original.includes(active),
    "Unrecognized review link",
  );
  const files =
    publication && manifest(folder, publication.digest, target.digest);
  await check(browser, target, fetchPage);
  const linked = original.replace(pending, active);
  const updated = publication
    ? await confirm(linked, files, publication.request)
    : linked;
  status(updated);
  assert.equal(
    sha256(readFileSync(demo)),
    target.digest,
    "Demo changed during verification",
  );
  assert.equal(
    readFileSync(file, "utf8"),
    original,
    "README changed during verification",
  );
  if (original !== updated) writeFileSync(file, updated);
  return site + "#release-review";
}

async function main() {
  const verifyRelease = process.argv[2] === "--confirm-release";
  const activate = verifyRelease || process.argv[2] === "--activate-link";
  assert.equal(process.argv.length, verifyRelease ? 4 : activate ? 3 : 2);
  const target = activate ? null : deployment(process.env);
  const browser = await chromium.launch();
  try {
    if (activate) {
      const url = await activateLink(
        browser,
        resolve(__dirname, ".."),
        load,
        verifyRelease ? { digest: process.argv[3] } : null,
      );
      if (verifyRelease)
        console.log(
          `Verified the public release and all ${attachmentCount} attachments. Review the local README diff.`,
        );
      console.log(
        "Verified direct entry and reload. Local README points to",
        url,
      );
      return;
    }
    const count = await retry(() => check(browser, target));
    appendFileSync(
      process.env.GITHUB_STEP_SUMMARY,
      "## Public tour verified\n\nFive HTTPS responses matched `" +
        target.digest +
        "` on attempt " +
        count +
        ". Chromium verified all five decisions, the correction and the note in the exported report after a reload. It also reproduced the missing $25, reloaded the simulator report, followed five home links and opened PR #9 directly before reloading.\n",
    );
  } finally {
    await browser.close();
  }
}

module.exports = { deployment, check, retry, activateLink };
if (require.main === module)
  main().catch((error) => {
    console.error("Public verification failed.", error.message.split("\n")[0]);
    process.exitCode = 1;
  });
