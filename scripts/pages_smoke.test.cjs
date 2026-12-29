const { test } = require("node:test");
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { createHash } = require("node:crypto");
const { deployment, check, retry, activateLink } = require("./pages_smoke.cjs");
const {
  status,
  confirm,
  manifest,
  project,
  sha256,
  site,
} = require("./release_readme.cjs");
const { tag } = require("../app/release.json");
const html = readFileSync("demo/interactive/index.html");
const env = {
  GITHUB_REPOSITORY: "example/workshop",
  PAGE_URL: "https://example.github.io/workshop/",
  HTML_SHA256: createHash("sha256").update(html).digest("hex"),
};
const target = deployment(env);

test("the URL is bound to this HTTPS project and the reviewed digest", () => {
  for (const page of [
    "http://example.github.io/workshop/",
    "https://example.github.io/other/",
    "https://another.github.io/workshop/",
    target.url + "?key=value",
    target.url + "#report",
  ])
    assert.throws(() => deployment({ ...env, PAGE_URL: page }));
  assert.throws(() => deployment({ ...env, HTML_SHA256: "0" }));
});
test("a persistent mismatch fails after four attempts without live requests", async () => {
  const waited = [];
  const messages = [];
  await assert.rejects(
    retry(
      async () => {
        throw Error("untrusted contents");
      },
      async (ms) => waited.push(ms),
      (message) => messages.push(message),
    ),
    /could not be verified/,
  );
  assert.deepEqual(waited, [5000, 15000, 30000]);
  assert.deepEqual(
    messages,
    [1, 2, 3, 4].map((i) => "Pages check failed on attempt " + i),
  );
});

function response(body) {
  return {
    status: () => 200,
    headers: () => ({ "content-type": "text/html; charset=utf-8" }),
    body: async () => body,
  };
}

test("Chromium checks three reloads, a direct entry, the saved report and five home links after stale content", async () => {
  const browser = await chromium.launch();
  let calls = 0;
  try {
    const fixture = async (route) => {
      assert.equal(route.request().url(), target.url);
      calls++;
      return response(calls === 2 ? Buffer.from("old") : html);
    };
    const attempt = await retry(
      () => check(browser, target, fixture),
      async () => {},
      () => {},
    );
    assert.equal(attempt, 2);
    assert.equal(calls, 7);
  } finally {
    await browser.close();
  }
});

test("a recovered final score cannot conceal an overwritten first decision", async () => {
  const browser = await chromium.launch();
  let calls = 0;
  try {
    const lostFirstDecision = {
      async newPage(options) {
        const page = await browser.newPage(options);
        await page.addInitScript(() => {
          const key = "ri:practice:1:tour";
          const saved = JSON.parse(sessionStorage.getItem(key));
          if (saved) {
            saved.first = saved.answers;
            sessionStorage.setItem(key, JSON.stringify(saved));
          }
        });
        return page;
      },
    };
    await assert.rejects(
      check(lostFirstDecision, target, async () => {
        calls++;
        return response(html);
      }),
      { code: "ERR_ASSERTION", actual: 5, expected: 4 },
    );
    assert.equal(calls, 2);
  } finally {
    await browser.close();
  }
});

test("the PR #9 shortcut activates only after fresh direct entry and a byte-matched reload", async () => {
  const { mkdtempSync, rmSync, mkdirSync, writeFileSync } = require("node:fs");
  const { join } = require("node:path");
  const path = mkdtempSync(join(require("node:os").tmpdir(), "ri-pages-"));
  const browser = await chromium.launch();
  try {
    const file = join(path, "README.md");
    const demo = join(path, "demo", "interactive");
    mkdirSync(demo, { recursive: true });
    writeFileSync(join(demo, "index.html"), html);
    const live = site + "#release-review";
    const overview = readFileSync("README.md", "utf8");
    const original = overview
      .replace(status(overview).line, candidate)
      .replace(live, "docs/RELEASE_REVIEW.md");
    const expected = original.replace(
      "](docs/RELEASE_REVIEW.md)**",
      "](" + live + ")**",
    );
    assert.notEqual(original, expected);
    writeFileSync(file, original);
    const content = () => readFileSync(file, "utf8");
    let calls = 0;
    await assert.rejects(
      activateLink(browser, path, async () =>
        response(++calls === 5 ? Buffer.from("stale") : html),
      ),
    );
    assert.equal(calls, 5);
    assert.equal(content(), original);
    const serve = async (route) => {
      assert.equal(route.request().url(), site);
      return response(html);
    };
    assert.equal(await activateLink(browser, path, serve), live);
    assert.equal(content(), expected);
    await activateLink(browser, path, serve);
    assert.equal(content(), expected);
    assert.equal(status(expected).state, "candidate");

    // Both gates must pass before any README edit, even the Pages shortcut.
    writeFileSync(file, original);
    const { digest, request } = fixture(path);
    let called = false;
    await assert.rejects(
      activateLink(browser, path, async () => response(Buffer.from("old")), {
        digest,
        request: async () => {
          called = true;
          throw Error("unexpected lookup");
        },
      }),
    );
    assert.equal(called, false);
    assert.equal(content(), original);
    await assert.rejects(
      activateLink(browser, path, serve, {
        digest,
        request: async () => ({ status: 404 }),
      }),
    );
    assert.equal(content(), original);
    await activateLink(browser, path, serve, { digest, request });
    assert.equal(status(content()).state, "published");
    assert.ok(content().includes(live));
    assert.ok(!content().includes(tag + " candidate"));
    assert.ok(
      content().includes(
        "releases/download/" +
          tag +
          "/Release-Intelligence-" +
          tag +
          "-launch.zip",
      ),
    );
    const final = content();
    await activateLink(browser, path, serve, { digest, request });
    assert.equal(content(), final);
  } finally {
    await browser.close();
    rmSync(path, { recursive: true, force: true });
  }
});

const current = status(readFileSync("README.md", "utf8"));
const candidate =
  current.state === "candidate"
    ? current.line
    : "**[" +
      tag +
      " candidate](docs/V160.md)** · [HTML](demo/interactive/index.html) · **Download raw file** · **Review PR #9**";
function fixture(folder) {
  const stem = "Release-Intelligence-" + tag;
  const names = [
    "Archive-results.json",
    "Cases.json",
    "Performance.json",
    "Coverage.json",
    "Release-comparison.md",
    "Release-notes.md",
    "Verification.md",
    "check_executions.py",
    ...[
      ".html",
      ".zip",
      "-launch.zip",
      "-introduction.mp4",
      "-demo.mp4",
      "-transcript.txt",
      "-payment-case.pdf",
      "-publication.pdf",
      "-portfolio.pdf",
    ].map((ext) => stem + ext),
  ];
  const rows = new Map(
    names.map((name) => [name, sha256(name.endsWith(".html") ? html : name)]),
  );
  const contents = names
    .map((name) => rows.get(name) + "  " + name + "\n")
    .join("");
  const digest = sha256(contents);
  rows.set("SHA256SUMS", digest);
  assert.equal(rows.size, 18);
  const prefix = "https://github.com/" + project + "/releases";
  const release = {
    tag_name: tag,
    html_url: prefix + "/tag/" + tag,
    draft: false,
    prerelease: false,
    published_at: "2026-12-28T12:00:00Z",
    assets: [...rows].map(([name, value]) => ({
      name,
      digest: "sha256:" + value,
      state: "uploaded",
      browser_download_url: prefix + "/download/" + tag + "/" + name,
    })),
  };
  if (folder) {
    const { mkdirSync, writeFileSync } = require("node:fs");
    const { join } = require("node:path");
    const dir = join(folder, ".local/releases", tag, digest.slice(0, 16));
    mkdirSync(dir, { recursive: true });
    writeFileSync(join(dir, "SHA256SUMS"), contents);
    assert.deepEqual(manifest(folder, digest, sha256(html)), rows);
    assert.throws(() => manifest(folder, digest, "0".repeat(64)));
    assert.throws(() =>
      manifest(folder, digest.slice(0, 16) + "f".repeat(48), sha256(html)),
    );
    // A checksum file with the right number of rows can still omit an asset.
    for (const name of [
      stem + "-portfolio.pdf",
      "Performance.json",
      "Coverage.json",
      "Release-comparison.md",
    ]) {
      const changed = contents.replace(name, "substitute.txt");
      const wrong = sha256(changed);
      const other = join(folder, ".local/releases", tag, wrong.slice(0, 16));
      mkdirSync(other, { recursive: true });
      writeFileSync(join(other, "SHA256SUMS"), changed);
      assert.throws(
        () => manifest(folder, wrong, sha256(html)),
        /Missing required attachment/,
      );
    }
  }
  return {
    digest,
    rows,
    release,
    request: async (url, options) => {
      assert.equal(
        url,
        "https://api.github.com/repos/" + project + "/releases/tags/" + tag,
      );
      assert.equal(options.method, "GET");
      assert.equal(options.redirect, "error");
      return { status: 200, json: async () => release };
    },
  };
}

test("only a published release with the entire reviewed set can replace candidate links", async () => {
  const md = readFileSync("README.md", "utf8");
  const text = md
    .replace(status(md).line, candidate)
    .replace("](docs/RELEASE_REVIEW.md)**", "](" + site + "#release-review)**");
  assert.equal(status(text).state, "candidate");
  const { request, rows } = fixture();
  const result = await confirm(text, rows, request);
  assert.ok(
    result.includes("/Release-Intelligence-" + tag + "-portfolio.pdf)"),
  );
  assert.equal(await confirm(result, rows, request), result);
  for (const invalid of [
    text + candidate,
    text.replace("<!-- release:end -->", ""),
    text.replace("Download raw file", "Download"),
    result.replace("#release-review", ""),
    result.replace("-launch.zip", "-incorrect.zip"),
    result + candidate,
  ]) {
    assert.throws(() => status(invalid));
  }
  for (const mutate of [
    (r) => (r.draft = true),
    (r) => (r.prerelease = true),
    (r) => (r.tag_name = "v15.0.0"),
    (r) => (r.html_url += "/old"),
    (r) => (r.published_at = null),
    (r) => r.assets.pop(),
    (r) => (r.assets[0].state = "pending"),
    (r) => (r.assets[0] = r.assets[1]),
    (r) => (r.assets[0].browser_download_url += "/wrong"),
    (r) => (r.assets[1].digest = null),
    (r) => (r.assets.at(-1).digest = "sha256:" + "0".repeat(64)),
  ]) {
    const f = fixture();
    mutate(f.release);
    await assert.rejects(confirm(text, f.rows, f.request));
  }
});
