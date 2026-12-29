const { build, transformSync } = require("esbuild");
const { deflateRaw } = require("pako");
const { inflateRawSync } = require("node:zlib");
const assert = require("node:assert/strict");
const { readFileSync, mkdirSync, writeFileSync } = require("node:fs");
const { dirname, resolve } = require("node:path");
process.chdir(resolve(__dirname, ".."));

// Embed only the observations used on screen. There is no service in this edition.
const panel = require("../evaluation/v12/challenge/report.json");
function receipt(id) {
  const rows = panel.rows.filter((row) => row.id === id);
  const row = rows[0];
  if (
    rows.length !== 1 ||
    row.steps.length !== 3 ||
    (row.target === "PASS") !==
      (row.observed === row.independent && row.asserted === row.independent) ||
    !["PASS", "HOLD"].includes(row.action) ||
    !["PASS", "HOLD"].includes(row.target)
  )
    throw Error("Inconsistent receipt " + id);
  return row;
}
const bill = receipt("C72873");
if (!bill.triple || panel.model !== "qwen3.5:27b")
  throw Error("Expected the recorded utility example and Qwen study");
const challenges = ["C45659", "C38811", "C82570"].map(receipt);

function investigation(name, requirement) {
  const report = require("../evaluation/v12.11/" + name + ".json");
  const { rule, test, generated, path, line, runs, dates } = report;
  const order = ["baseline", "candidate", "control", "regression", "repair"];
  if (
    report.requirement !== requirement ||
    !rule ||
    !test ||
    !generated ||
    runs.length !== order.length ||
    runs[0].revision !== runs[2].revision ||
    runs[1].revision !== runs[3].revision ||
    runs[1].revision === runs[4].revision ||
    runs[0].testSourceSha256 !== runs[1].testSourceSha256 ||
    new Set(runs.slice(2).map((r) => r.testSourceSha256)).size !== 1
  )
    throw Error("Invalid investigation " + requirement);
  const records = runs.map(
    (
      {
        id,
        tests,
        passed,
        failed,
        mavenExit,
        boundary,
        assertion,
        revision,
        statement,
        testSourceSha256,
        gateExit,
        decision,
      },
      i,
    ) => {
      const outcome = i === 3 ? "failure" : "passed";
      if (
        id !== order[i] ||
        !decision ||
        failed !== Number(i === 3) ||
        mavenExit !== failed ||
        passed !== (i < 2 ? 2 : 3) - failed ||
        Object.keys(tests).length !== passed + failed ||
        Object.keys(tests).some(
          (k) => tests[k] !== (k === test ? outcome : "passed"),
        ) ||
        boundary !== (i < 2 ? "missing" : outcome) ||
        (i < 2
          ? test in tests || assertion != null
          : assertion?.test !== test ||
            tests[test] !== outcome ||
            (assertion.actual !== assertion.expected) !== (i === 3))
      )
        throw Error("Unexpected test outcome " + requirement + " · " + id);
      return {
        id,
        tests,
        passed,
        failed,
        mavenExit,
        boundary,
        assertion,
        revision,
        statement,
        testSourceSha256,
        gateExit,
        decision,
      };
    },
  );
  return {
    rule,
    requirement,
    test,
    generated,
    path,
    line,
    dates,
    runs: records,
  };
}
const reviews = {
  java: investigation("regression", "LOAN-14"),
  rebate: investigation("rebate", "REBATE-7"),
};

// pdf-lib already brings the pinned pako codec into the portable edition.
// Compress repeated records at build time, never code. Check the exact decoded
// JSON with an independent inflater. No async boot, remote file or eval needed.
function packRecords({ path }) {
  if (!path.startsWith(resolve("evaluation") + "/")) return;
  const source = readFileSync(path);
  if (source.length < 4096) return;
  const data = JSON.parse(source);
  const packed = Buffer.from(deflateRaw(JSON.stringify(data), { level: 9 }));
  assert.deepEqual(JSON.parse(inflateRawSync(packed)), data);
  return {
    loader: "js",
    contents: `
      import { inflateRaw } from "pako";
      const compressed = Uint8Array.from(atob("${packed.toString("base64")}"), c => c.charCodeAt(0));
      export default JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(inflateRaw(compressed)));
    `,
  };
}

const portableAssets = {
  name: "offline-assets",
  setup(builder) {
    builder.onLoad({ filter: /\/evaluation\/.*\.json$/ }, packRecords);
    // The Northstar brief is the only generated PDF. Include its two
    // Helvetica faces and the complete character encodings. The PR #9 PDF
    // is embedded verbatim and never needs this renderer.
    builder.onLoad(
      { filter: /\/@pdf-lib\/standard-fonts\/es\/.*\.compressed\.json$/ },
      ({ path }) => {
        if (/\/(Helvetica(-Bold)?|all-encodings)\.compressed\.json$/.test(path))
          return;
        return { loader: "json", contents: "null" };
      },
    );
  },
};

async function bundle() {
  const result = await build({
    plugins: [portableAssets],
    entryPoints: ["demo/studio-entry.tsx"],
    bundle: true,
    platform: "browser",
    target: "es2020",
    jsx: "automatic",
    preserveSymlinks: true,
    // Keep data-bearing whitespace in generated JS strings escaped on one line.
    supported: { "template-literal": false },
    minify: true,
    legalComments: "inline",
    write: false,
    define: {
      "process.env.NODE_ENV": '"production"',
      PORTFOLIO_PDF: JSON.stringify(
        readFileSync("app/portfolio/Portfolio.pdf").toString("base64"),
      ),
      PUBLICATION_PDF: JSON.stringify(
        readFileSync("app/publication/Release-review.pdf").toString("base64"),
      ),
      PORTABLE_BILL: JSON.stringify(bill),
      PORTABLE_CHALLENGES: JSON.stringify(challenges),
      PORTABLE_REVIEWS: JSON.stringify(reviews),
    },
  });
  assert.equal(result.warnings.length, 0, "Unexpected portable build warning");
  return result.outputFiles[0].text;
}
const read = (file) => readFileSync(file, "utf8").replace(/\r\n/g, "\n");
const notices = [
  "react/LICENSE",
  "react-dom/LICENSE",
  "scheduler/LICENSE",
  "lucide-react/LICENSE",
  "@fontsource-variable/inter/LICENSE",
  "pdf-lib/LICENSE.md",
  "pdf-lib/node_modules/tslib/LICENSE.txt",
  "pdf-lib/node_modules/tslib/CopyrightNotice.txt",
  "@pdf-lib/standard-fonts/LICENSE.md",
  "@pdf-lib/upng/LICENSE",
  "pako/LICENSE",
]
  .map((path) => path + "\n" + read("node_modules/" + path))
  .join("\n\n");
const font = readFileSync(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
).toString("base64");
const css = transformSync(
  `
${read("app/studio/studio.css")}
${read("app/incident/incident.css")}
${read("demo/evidence.css")}
${read("demo/signature.css")}
${read("app/regression/strength.css")}
${read("app/regression/investigation14.css")}
${read("app/decision/race14.css")}
${read("app/challenge/workshop.css")}
${read("app/challenge/blind144.css")}
${read("app/architecture/trace.css")}
${read("app/proof/proof.css")}
${read("app/portfolio/portfolio.css")}
${read("app/publication/publication.css")}
${read("app/ai-evaluation/evaluation.css")}
`,
  {
    loader: "css",
    minifyWhitespace: true,
    legalComments: "inline",
    charset: "utf8",
  },
).code;

async function main() {
  const js = await bundle();
  const html = `<!DOCTYPE html>
<html lang="en" data-theme="light"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'none'; base-uri 'none'; object-src 'none'; form-action 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src data: blob:">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Interactive tour · Release Intelligence</title>
<link rel="icon" href="data:,">
<style>
@font-face{font-family:"Inter Variable";font-weight:100 900;src:url(data:font/woff2;base64,${font}) format("woff2")}
body{margin:0;background:#f4f7fa}html[data-theme=dark]{color-scheme:dark}html[data-theme=dark] body{background:#081d2b}
${css}
</style>
</head><body><div id="root"></div><noscript>Enable JavaScript to play this local release scenario. No network connection is required.</noscript>
<template id="third-party-licenses">${notices.replaceAll("&", "&amp;").replaceAll("<", "&lt;")}</template>
<script>${js.replace(/<\/script/gi, "<\\/script")}</script></body></html>
`;
  const file = "demo/interactive/index.html";
  if (process.argv.includes("--check")) {
    if (read(file) !== html)
      throw Error(
        "Portable demo differs from its source. Run npm run demo:build.",
      );
  } else {
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, html);
  }
  console.log(file + " · " + Buffer.byteLength(html) + " bytes");
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
