// The Python supervisor supplies the loopback port of its disposable build.
// The only data leaving this process are bounded observations and stage names.
const assert = require("node:assert/strict");
const { writeSync } = require("node:fs");
const { webkit, expect } = require("@playwright/test");

const origin = "http://127.0.0.1:" + Number(process.env.RI_WEB_PORT);
const build = process.argv[2];
const trials = 6;

// The supervisor owns a private stream. Flush each observation before the
// next await so an interrupted batch still describes the active trials.
function record(event) {
  writeSync(1, JSON.stringify(event) + "\n");
}

async function frames(page) {
  await page.evaluate(
    () =>
      new Promise((done) =>
        requestAnimationFrame(() => requestAnimationFrame(() => done())),
      ),
  );
}

async function sample(browser, arm, trial, exercise) {
  const step = (phase, values = {}) => record({ arm, trial, phase, values });
  step("navigation");
  let page;
  let invalid = false;
  try {
    page = await browser.newPage({
      serviceWorkers: "block",
      viewport: { width: 390, height: 844 },
    });
    page.setDefaultTimeout(8000);
    page.on("pageerror", () => {
      invalid = true;
    });
    await page.context().route("**/*", (route) => {
      if (new URL(route.request().url()).origin === origin)
        return route.continue();
      invalid = true;
      return route.abort();
    });
    const observations = await exercise(page, step);
    assert(!invalid);
    step("complete", observations);
  } catch {
    // Do not surface page contents, URLs, paths, XML or reporter diagnostics.
    step("failed");
    throw Error("Journey failed");
  } finally {
    await page?.close();
  }
}

async function intake(page, step) {
  await page.goto(origin + "/intake");
  await page.getByRole("button", { name: /Your JUnit XML/ }).click();
  await page.getByLabel("JUnit report").setInputFiles({
    name: "sample.xml",
    mimeType: "application/xml",
    buffer: Buffer.from(
      '<testsuite tests="1"><testcase classname="desk.Price" name="tax"/></testsuite>',
    ),
  });
  step("focus");
  await page.evaluate(() => {
    // Exercise the same interleaving in both builds. A free-running animation
    // frame can precede the React commit and miss the race altogether.
    const request = window.requestAnimationFrame;
    const cancel = window.cancelAnimationFrame;
    const waiting = new Map();
    let handle = -1;
    window.addEventListener(
      "click",
      () => {
        window.requestAnimationFrame = (callback) => {
          waiting.set(handle, callback);
          return handle--;
        };
        window.cancelAnimationFrame = (id) => {
          if (!waiting.delete(id)) cancel.call(window, id);
        };
      },
      { capture: true, once: true },
    );
    const observer = new MutationObserver(() => {
      const field = document.querySelector(
        'main[data-intake="mapping"] input:not([type="file"]):enabled',
      );
      if (!field) return;
      observer.disconnect();
      field.focus();
      window.firstEditSelected = document.activeElement === field;
      window.requestAnimationFrame = request;
      window.cancelAnimationFrame = cancel;
      for (const callback of waiting.values()) request.call(window, callback);
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributeFilter: ["disabled"],
    });
  });
  await page.getByRole("button", { name: "Continue to mapping" }).click();
  const repo = page.getByLabel("Repository");
  await expect(repo).toBeEditable();
  await frames(page);
  assert(await page.evaluate(() => window.firstEditSelected));
  const focus = await repo.evaluate((el) => {
    if (document.activeElement === el) return "repository";
    if (document.activeElement === document.querySelector("main h1"))
      return "heading";
    return "other";
  });
  // No fill() or refocus here. Type into whichever control actually has focus.
  await page.keyboard.insertText("example/shop");
  await frames(page);
  const retained = (await repo.inputValue()) === "example/shop";
  if (!retained) return { focus, retained, warning: null };
  step("preview", { focus, retained });
  await page.getByLabel("Revision").fill("build-1");
  await page.getByLabel("Changed paths").fill("shop/tax.py");
  await page.getByLabel("Key", { exact: true }).fill("PAY-22");
  await page.getByLabel("Expected behavior").fill("Apply tax before discount");
  await page.getByLabel("Files or directories").fill("shop/");
  await page
    .getByLabel("Required test IDs")
    .fill("desk.Price::tax\ndesk.Price::discount");
  const [preview] = await Promise.all([
    page.waitForResponse(origin + "/api/intake/preview"),
    page.getByRole("button", { name: "Check evidence" }).click(),
  ]);
  assert.equal(preview.status(), 200);
  assert.equal(preview.request().postDataJSON().policy.repo, "example/shop");
  const message = "PAY-22 has missing evidence";
  const warning = (await preview.json()).hard.includes(message);
  step("preview", { warning });
  await expect(page.getByText(message)).toBeVisible();
  return { focus, retained, warning };
}

function query(url, value) {
  return (
    url.origin === origin &&
    url.pathname === "/api/reviews" &&
    url.searchParams.get("q") === value
  );
}

async function queue(page, step, arm, arrive) {
  await page.goto(origin + "/reviews");
  const list = page.locator(".queueBox");
  const search = page.getByRole("searchbox", { name: "Search reviews" });
  await expect(list.getByRole("link", { name: /Northstar/i })).toBeVisible();
  const empty = "nonexistent-test-project";
  const release = Promise.withResolvers();
  let held = false;
  let lateResponse = false;
  try {
    if (arm === "reordered") {
      // Hold a real empty response until the newer search has rendered.
      step("hold");
      await page.route(
        (url) => query(url, empty),
        async (route) => {
          try {
            const response = await route.fetch({
              maxRedirects: 0,
              timeout: 8000,
            });
            assert.equal(response.status(), 200);
            assert.equal((await response.json()).total, 0);
            held = true;
            await release.promise;
            await route.fulfill({ response });
          } catch {
            await route.abort().catch(() => {});
          }
        },
        { times: 1 },
      );
      await search.fill(empty);
      await expect(page).toHaveURL(/[?&]q=nonexistent-test-project(?:&|$)/);
      await expect.poll(() => held, { timeout: 8000 }).toBe(true);
      await search.clear();
    }
    if (arm === "parallel") {
      // Wait for all three browser requests at a barrier before forwarding.
      await page.route(
        (url) => query(url, "parcel"),
        async (route) => {
          await arrive();
          await route.continue();
        },
        { times: 1 },
      );
    }
    step("filter");
    const [filtered] = await Promise.all([
      page.waitForResponse((response) =>
        query(new URL(response.url()), "parcel"),
      ),
      search.pressSequentially("parcel"),
    ]);
    const status = filtered.status();
    step("filter", { status });
    assert.equal(status, 200);
    const body = await filtered.json();
    assert.equal(body.total, 1);
    assert.equal(body.items.length, 1);
    const id = body.items[0].id;
    assert(Number.isSafeInteger(id) && id > 0);
    const link = list.getByRole("link", { name: /parcel/i });
    await expect(link).toHaveAttribute(
      "href",
      /[?&]q=parcel&run=\d+#selected$/,
    );
    if (arm === "reordered") {
      step("release");
      const delayed = page.waitForResponse((response) =>
        query(new URL(response.url()), empty),
      );
      release.resolve();
      const delivered = await delayed;
      assert.equal(delivered.status(), 200);
      assert.equal((await delivered.json()).total, 0);
      await frames(page);
      lateResponse = true;
    }
    step("identity", { lateResponse });
    await expect(search).toHaveValue("parcel");
    await expect(list.getByRole("link")).toHaveCount(1);
    const href = new URL(await link.getAttribute("href"), page.url());
    const matched =
      href.searchParams.get("run") === String(id) &&
      href.searchParams.get("q") === "parcel";
    step("identity", { matched });
    await link.click();
    await expect(page).toHaveURL(href.href);
    step("restore");
    await page.reload();
    await expect(search).toHaveValue("parcel");
    await expect(
      page.getByRole("heading", { name: /500 g parcels/ }),
    ).toBeVisible();
    const restored =
      page.url() === href.href &&
      (await link.getAttribute("href")) ===
        href.pathname + href.search + href.hash;
    return {
      clients: arm === "parallel" ? 3 : 1,
      status,
      matched,
      restored,
      lateResponse,
    };
  } finally {
    release.resolve();
  }
}

async function run() {
  assert(["deferred", "current"].includes(build));
  const browser = await webkit.launch();
  record({ browserVersion: browser.version() });
  try {
    for (let i = 1; i <= trials; i++) {
      await sample(browser, build, i, intake);
      if (build !== "current") continue;
      for (const arm of ["baseline", "reordered"]) {
        await sample(browser, arm, i, (page, step) => queue(page, step, arm));
      }
      if (i % 3 === 0) {
        let waiting = 0;
        const gate = Promise.withResolvers();
        const arrive = () => {
          if (++waiting === 3) gate.resolve();
          return gate.promise;
        };
        try {
          await Promise.all(
            [i - 2, i - 1, i].map((n) =>
              sample(browser, "parallel", n, (page, step) =>
                queue(page, step, "parallel", arrive),
              ),
            ),
          );
          assert.equal(waiting, 3);
        } finally {
          gate.resolve();
        }
      }
    }
  } finally {
    await browser.close();
  }
  record({ finished: true });
}
run().catch(() => {
  process.exitCode = 1;
});
