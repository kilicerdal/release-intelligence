// Check every annotation without visiting an external page or running any PDF action.
const { PDFDocument, PDFName, PDFString, PDFHexString } = require("pdf-lib");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const assert = require("node:assert/strict");
const record = require("../evaluation/publication/release.json");
const repo = "https://github.com/kilicerdal/release-intelligence";
const release = repo + "/releases/tag/" + record.tag;
const runs = repo + "/actions/runs/";
const proposal = record.runs.proposal;
const publication = [
  [
    release,
    runs + record.firstRun,
    repo + "/commit/" + record.fixCommit,
    repo + "/commit/" + proposal.commit,
    repo + "/pull/" + record.pull,
  ],
  [
    release,
    runs + proposal.id + "/attempts/" + proposal.attempt,
    runs + record.runs.main.id,
    runs + record.pages,
    "https://kilicerdal.github.io/release-intelligence/#case-review",
  ],
];

async function check(bytes, pages) {
  const pdf = await PDFDocument.load(bytes, { updateMetadata: false });
  assert.equal(pdf.getPageCount(), pages.length);
  const get = (item, key) => item.lookup(PDFName.of(key));
  for (const [i, page] of pdf.getPages().entries()) {
    const links = [];
    const annotations = page.node.Annots();
    assert.equal(
      annotations?.size(),
      pages[i].length,
      "Changed PDF annotation count",
    );
    for (let j = 0; j < annotations.size(); j++) {
      const item = annotations.lookup(j);
      assert.equal(get(item, "Subtype").toString(), "/Link");
      const action = get(item, "A");
      assert.equal(get(action, "S").toString(), "/URI");
      const uri = get(action, "URI");
      assert(uri instanceof PDFString || uri instanceof PDFHexString);
      links.push(uri.decodeText());
    }
    assert.deepEqual(
      links.sort(),
      [...pages[i]].sort(),
      "Unexpected PDF destination",
    );
  }
}
async function main(folder) {
  const read = (name, source) =>
    readFileSync(
      folder ? resolve(folder, name) : resolve(__dirname, "..", source),
    );
  const brief = read(
    "Release-review.pdf",
    "app/publication/Release-review.pdf",
  );
  await check(brief, publication);
  await check(
    read("Case-study.pdf", "showcase/Release-Intelligence-v15.0.0.pdf"),
    [[repo]],
  );
  await check(read("Portfolio.pdf", "app/portfolio/Portfolio.pdf"), [
    [
      "https://kilicerdal.github.io/release-intelligence/#case-review",
      "https://kilicerdal.github.io/release-intelligence/#portfolio",
      repo + "/pull/" + record.pull,
      runs + record.runs.main.id,
      repo,
    ],
  ]);
  console.log(
    "Three PDFs · four pages · 16 PDF links matched the publication records",
  );
}
if (require.main === module)
  main(process.argv[2]).catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
module.exports = { check, publication };
