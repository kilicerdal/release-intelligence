// Only the explicit confirmation command reads public metadata. No API writes.
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { tag } = require("../app/release.json");

const project = "kilicerdal/release-intelligence";
const site = "https://kilicerdal.github.io/release-intelligence/";
const source = "https://github.com/" + project + "/releases";
const release = source + "/tag/" + tag;
const downloads = source + "/download/" + tag + "/";
const stem = "Release-Intelligence-" + tag;
const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");
const attachments = [
  stem + ".html",
  stem + ".zip",
  stem + "-launch.zip",
  stem + "-payment-case.pdf",
  stem + "-publication.pdf",
  stem + "-portfolio.pdf",
  stem + "-introduction.mp4",
  stem + "-demo.mp4",
  stem + "-transcript.txt",
  "Performance.json",
  "Coverage.json",
  "Release-comparison.md",
  "Verification.md",
  "Cases.json",
  "Archive-results.json",
  "check_executions.py",
  "Release-notes.md",
  "SHA256SUMS",
];
const published = [
  "**[" + tag + " release](" + release + ")**",
  "[Offline HTML](" + downloads + stem + ".html)",
  "[Portfolio PDF](" + downloads + stem + "-portfolio.pdf)",
  "[Offline kit](" + downloads + stem + "-launch.zip)",
  "[Checksums](" + downloads + "SHA256SUMS)",
  "[Release guide](docs/V160.md)",
].join(" · ");

function status(text) {
  const start = "<!-- release:start -->\n";
  const end = "\n<!-- release:end -->";
  assert.equal(text.split(start).length, 2);
  assert.equal(text.split(end).length, 2);
  const line = text.split(start)[1].split(end)[0];
  assert.ok(text.includes(start + line + end) && !line.includes("\n"));
  const candidate = tag + " candidate";
  if (line === published) {
    assert.ok(!text.includes(candidate));
    assert.ok(text.includes("](" + site + "#release-review)**"));
    return { line, state: "published" };
  }
  assert.ok(line.startsWith("**[" + candidate + "](docs/V160.md)**"));
  assert.equal(text.split(candidate).length, 2);
  assert.ok(line.includes("](demo/interactive/index.html)"));
  assert.ok(line.includes("**Download raw file**"));
  assert.ok(line.includes("**Review PR #9**"));
  assert.ok(!text.includes(downloads) && !text.includes(release));
  return { line, state: "candidate" };
}

// The full digest is taken from release_assets --check before upload.
// The manifest itself is one of the attachments and cannot list itself.
function manifest(folder, digest, demoDigest) {
  assert.match(digest, /^[a-f0-9]{64}$/);
  const bytes = readFileSync(
    resolve(folder, ".local/releases", tag, digest.slice(0, 16), "SHA256SUMS"),
  );
  assert.equal(sha256(bytes), digest, "The reviewed manifest changed");
  const files = new Map([["SHA256SUMS", digest]]);
  for (const line of bytes.toString("utf8").trimEnd().split("\n")) {
    const match = /^([a-f0-9]{64})  ([A-Za-z0-9][\w.-]*)$/.exec(line);
    assert.ok(match && !files.has(match[2]), "Invalid or duplicate attachment");
    files.set(match[2], match[1]);
  }
  assert.equal(files.size, attachments.length);
  for (const name of attachments)
    assert.ok(files.has(name), "Missing required attachment " + name);
  assert.equal(files.get(stem + ".html"), demoDigest, "Different release demo");
  return files;
}

async function confirm(text, files, request = fetch) {
  const original = status(text);
  const url =
    "https://api.github.com/repos/" + project + "/releases/tags/" + tag;
  const res = await request(url, {
    method: "GET",
    redirect: "error",
    headers: {
      Accept: "application/vnd.github+json",
      "Cache-Control": "no-cache",
    },
    signal: AbortSignal.timeout(12000),
  });
  assert.equal(res.status, 200, "Cannot verify the public release");
  const data = await res.json();
  assert.equal(data.tag_name, tag);
  assert.equal(data.html_url, release);
  assert.equal(data.draft, false);
  assert.equal(data.prerelease, false);
  assert.ok(
    typeof data.published_at === "string" &&
      Number.isFinite(Date.parse(data.published_at)),
  );
  assert.ok(Array.isArray(data.assets) && data.assets.length === files.size);
  const expected = new Map(files);
  for (const asset of data.assets) {
    assert.ok(expected.has(asset.name), "Unexpected or duplicate attachment");
    assert.equal(asset.state, "uploaded");
    assert.equal(asset.browser_download_url, downloads + asset.name);
    assert.equal(
      asset.digest,
      "sha256:" + expected.get(asset.name),
      asset.name,
    );
    expected.delete(asset.name);
  }
  assert.equal(expected.size, 0);
  const result = text.replace(original.line, published);
  assert.equal(status(result).state, "published");
  return result;
}

module.exports = {
  status,
  manifest,
  confirm,
  site,
  project,
  sha256,
  attachmentCount: attachments.length,
};
