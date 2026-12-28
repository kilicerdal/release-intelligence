const { test } = require("node:test");
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { createHash } = require("node:crypto");
const { deployment, check, retry } = require("./pages_smoke.cjs");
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

test("Chromium checks both reloads, the saved report and four home links after stale content", async () => {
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
    assert.equal(calls, 5);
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
