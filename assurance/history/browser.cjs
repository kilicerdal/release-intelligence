// Execute reviewed, pinned excerpts only. No caller-provided TypeScript is accepted.
const fs = require("node:fs");
const { createHash } = require("node:crypto");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium, expect: baseExpect } = require("@playwright/test");
const { transformSync } = require("esbuild");
const expect = baseExpect.configure({ timeout: 2500 });
const base = path.resolve(__dirname, "../../evaluation/v10/history");

function readPinned(name, expected) {
  const file = fs.readFileSync(path.join(base, name));
  assert.equal(createHash("sha256").update(file).digest("hex"), expected);
  return file.toString("utf8");
}
const cases = JSON.parse(
  readPinned(
    "protocol.json",
    "4d795073b1a419bfe8a126f3634e8bb397df364e4cea178fd28de709b1f6617e",
  ),
).cases;

async function compile(source) {
  const { code } = transformSync(source, {
    loader: "ts",
    format: "esm",
    target: "node24",
  });
  return import(
    "data:text/javascript;base64," + Buffer.from(code).toString("base64")
  );
}
function result(status, observation, original) {
  return { status, observation, original };
}

async function stories(page, [data, check]) {
  const { projectStories, exercise } = await compile(
    data + "\nexport async function exercise(page,expect){\n" + check + "\n}",
  );
  const ids = ["playwright", "healthcare", "settlement", "agent-reliability"];
  const fields = ["problem", "decision", "evidence", "limit"];
  // Preserve the upstream component's conditional definition list and four cards.
  await page.setContent("<main></main>");
  await page.evaluate(
    ({ ids, fields, stories }) => {
      for (const id of ids) {
        const article = document.createElement("article");
        article.className = "main-project";
        article.id = id;
        const details = document.createElement("details");
        article.append(details);
        const label = document.createElement("summary");
        label.textContent = "Problem, decision, evidence & limitation";
        details.append(label);
        if (stories[id]) {
          const dl = document.createElement("dl");
          details.append(dl);
          for (const [i, item] of fields.entries()) {
            const dt = document.createElement("dt");
            dt.textContent = ["Problem", "Decision", "Evidence", "Limitation"][
              i
            ];
            const dd = document.createElement("dd");
            dd.textContent = stories[id][item];
            dl.append(dt, dd);
          }
        }
        document.querySelector("main").append(article);
      }
    },
    { ids, fields, stories: projectStories },
  );
  const complete = ids.filter((id) =>
    fields.every((field) => projectStories[id]?.[field]?.trim()),
  );
  const agent = await page.locator("#agent-reliability dd").allTextContents();
  const original = baseExpect.configure({ timeout: 400 });
  try {
    await exercise(page, original);
  } catch (e) {
    if (
      !e.message.includes("toHaveCount") ||
      !e.message.includes("Received") ||
      !e.message.includes("Expected")
    )
      throw e;
    if (complete.length !== 3 || agent.length !== 0) throw e;
    return result(
      "BLOCK",
      "Agent disclosure missing. Three of four projects have all four fields.",
      "FAIL · expected three cards, rendered four",
    );
  }
  assert.equal(complete.length, 4);
  assert.equal(agent.length, 4);
  assert.ok(agent.every((value) => value.trim()));
  return result(
    "PASS",
    "All four projects have a problem, decision, evidence and limitation.",
    "PASS · four cards and four labels per card",
  );
}

async function navigation(page, [helper]) {
  const { homeLink } = await compile(
    "export async function resolveLink(page,expect){\n" +
      helper +
      "\nreturn homeLink(page);\n}\nexport {resolveLink as homeLink};",
  );
  await page.setViewportSize({ width: 1440, height: 844 });
  await page.setContent(
    '<button id="study-menu-toggle" hidden>Phone menu</button>',
  );
  // Delay the first desktop render deterministically. An immediate read must
  // happen before a re-poll can find the navigation.
  const nav =
    '<nav aria-label="Study navigation"><details class="studio-more"><summary>More</summary><a href="/">← eAI Engineering</a></details></nav>';
  const delayed = page.getByRole("navigation", {
    name: "Study navigation",
    exact: true,
  });
  const adapter = {
    viewportSize: () => page.viewportSize(),
    locator: (selector) => page.locator(selector),
    getByRole: (role, options) => {
      const locator = page.getByRole(role, options);
      if (role === "navigation") {
        const visible = locator.isVisible.bind(locator);
        // Freeze the immediate observation at query issuance. Retrying
        // Playwright assertions still resolve against the live document.
        const initial = visible();
        locator.isVisible = () => initial;
      }
      return locator;
    },
  };
  page.setDefaultTimeout(900);
  const pending = homeLink(adapter, expect);
  await page.evaluate(
    (html) => document.body.insertAdjacentHTML("beforeend", html),
    nav,
  );
  await expect(delayed).toBeVisible();
  try {
    const link = await pending;
    await expect(link).toBeVisible();
    assert.equal(await link.getAttribute("href"), "/");
    return result(
      "PASS",
      "The desktop helper reached the home link after navigation attached.",
      "PASS · home link visible",
    );
  } catch (e) {
    if (
      !e.message.includes("study-menu-toggle") ||
      !e.message.includes("Timeout")
    )
      throw e;
    assert.equal(await page.locator("#study-menu-toggle").isVisible(), false);
    return result(
      "BLOCK",
      "The immediate check sent a desktop visitor to a hidden phone control.",
      "FAIL · hidden toggle timed out",
    );
  }
}

async function evidence(page, [source]) {
  const { run } = await compile(
    "export async function run(page,expect){let body;const test=(_name,fn)=>{body=fn};\n" +
      source +
      "\nawait body({page});}",
  );
  const routes = [
    ["order-once", "business-outcomes"],
    ["claim-twice", "delivery"],
  ];
  const clicks = [];
  const adapter = {
    goto: async (url) => {
      assert.equal(url, "/engineering");
      await page.setContent(
        routes
          .map(([slug, id]) => {
            const href = "/engineering/" + slug + "#" + id;
            return (
              '<aside><a href="' +
              href +
              '">Glossary</a></aside>' +
              '<div class="studio-case-actions"><a href="' +
              href +
              '">View test result</a></div>' +
              '<section hidden id="' +
              id +
              '"><button>First</button><button aria-pressed="false">Alternate</button></section>'
            );
          })
          .join(""),
      );
      await page.evaluate(() => {
        document.onclick = (event) => {
          const target = event.target;
          event.preventDefault();
          if (target.tagName === "A") {
            document.getElementById(
              target.getAttribute("href").split("#")[1],
            ).hidden = false;
            document.body.dataset.selected = target.parentElement.className;
          }
          if (target.tagName === "BUTTON")
            target.setAttribute("aria-pressed", "true");
        };
      });
    },
    locator: (selector) => {
      const item = page.locator(selector);
      if (selector.includes("href")) {
        const click = item.click.bind(item);
        item.click = async () => {
          await click();
          clicks.push(await page.locator("body").getAttribute("data-selected"));
        };
      }
      return item;
    },
  };
  try {
    await run(adapter, expect);
  } catch (e) {
    if (
      !e.message.includes("strict mode violation") ||
      !e.message.includes("resolved to 2 elements")
    )
      throw e;
    assert.equal(clicks.length, 0);
    return result(
      "BLOCK",
      "The checkout link matched two destinations with the same href.",
      "FAIL · strict locator matched two elements",
    );
  }
  assert.deepEqual(clicks, ["studio-case-actions", "studio-case-actions"]);
  return result(
    "PASS",
    "Checkout and claim journeys selected only the intended result links.",
    "PASS · two scoped journeys",
  );
}

(async () => {
  const browser = await chromium.launch();
  const output = [];
  try {
    for (const item of cases) {
      const exercise = {
        "STORY-1": stories,
        "NAV-2": navigation,
        "LINK-3": evidence,
      }[item.id];
      for (const row of item.checks) {
        const inputs = row.excerpts.map((s) =>
          readPinned("source/" + s.source, s.sourceSHA256),
        );
        const page = await browser.newPage();
        const requests = [];
        page.on("request", (request) => requests.push(request.url()));
        await page.route("**/*", (r) => r.abort());
        const value = await exercise(page, inputs);
        assert.deepEqual(requests, []);
        output.push({ id: item.id, commit: row.commit, ...value });
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
  process.stdout.write(JSON.stringify(output, null, 2) + "\n");
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
