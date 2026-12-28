const test = require("node:test");
const assert = require("node:assert/strict");
const { buildSync } = require("esbuild");
const { mkdirSync, mkdtempSync, rmSync } = require("node:fs");
const { resolve } = require("node:path");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const fixture = require("../evaluation/v10/library.json");

mkdirSync(".local", { recursive: true });
const dir = mkdtempSync(resolve(".local", "modules-"));
test.after(() => rmSync(dir, { recursive: true, force: true }));
function load(file) {
  const outfile = resolve(dir, file.split("/").at(-1) + ".cjs");
  buildSync({
    entryPoints: ["app/" + file],
    outfile,
    platform: "node",
    bundle: true,
    packages: "external",
    jsx: "automatic",
  });
  return require(outfile);
}
test("Project snapshot validates each directional pair before mapping", async () => {
  const { read, comparison } = load("investigate/snapshot.ts");
  assert.deepEqual(read(JSON.stringify(fixture)), fixture);
  for (const breakPair of [
    (x) => x.pairs.pop(),
    (x) => {
      x.pairs[1] = x.pairs[0];
    },
    (x) => {
      x.pairs[0].files[0].path = "../other";
    },
    (x) => {
      x.revisions[1].tests["library.LoanTest::dueDayIsInclusive"] = "unknown";
    },
  ]) {
    const copy = structuredClone(fixture);
    breakPair(copy);
    assert.throws(() => read(JSON.stringify(copy)));
  }
  const {
    repo,
    revisions: [{ id: a }, { id: b }],
  } = fixture;
  const ab = await comparison(repo, a, b, ["a.java", "b.java"]);
  assert.deepEqual(ab, await comparison(repo, a, b, ["b.java", "a.java"]));
  assert.notEqual(
    ab.digest,
    (await comparison(repo, b, a, ["a.java", "b.java"])).digest,
  );
});
test("The picker exposes missing test identities and separates the next hundred", () => {
  const { TestPicker } = load("investigate/TestPicker.tsx");
  const available = Array.from(
    { length: 101 },
    (_, i) => "example::case" + (i + 1),
  );
  const html = renderToStaticMarkup(
    React.createElement(TestPicker, {
      available,
      results: {},
      selected: new Set(),
      onChange: () => {},
    }),
  );
  assert.ok(html.includes("example::case100"));
  assert.ok(!html.includes("example::case101"));
  assert.ok(html.includes("Next checks"));
});
test("Receipts distinguish excess credit from the guarded repair", () => {
  const { Receipt, credits } = load("decision/DecisionEvidence.tsx");
  assert.equal(credits([6000, 5000]), "$60 + $50");
  const card = (guarded) =>
    renderToStaticMarkup(React.createElement(Receipt, { guarded }));
  assert.match(card(false), /\$10 over the limit/);
  assert.match(card(true), /Within the limit/);
  assert.doesNotMatch(card(true), /over the limit/);
});
test("Every new workspace is reachable without granting restricted destinations", () => {
  const { commands } = load("workspace-commands.ts");
  const rows = commands({
    query: "?run=17",
    assessment: { portal: false, workbench: false },
  });
  for (const route of [
    "/proof",
    "/regression-story",
    "/ai-evaluation",
    "/portfolio",
    "/regression-story/payment",
  ]) {
    assert.equal(rows.filter((row) => row.path === route).length, 1);
  }
  assert.ok(!rows.some((row) => ["/portal", "/workbench"].includes(row.path)));
});
