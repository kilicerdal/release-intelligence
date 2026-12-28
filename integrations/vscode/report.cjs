/** Shared read-only adapter for VS Code diagnostics and IntelliJ output filters. */
const fs = require("node:fs");
const path = require("node:path");

function valid(condition) {
  if (!condition) throw new Error("Invalid Release Intelligence snapshot");
}

function text(value) {
  valid(
    typeof value === "string" &&
      value.trim().length > 0 &&
      value.length <= 1024 &&
      !/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(value),
  );
  return value;
}

function readFile(root, relative) {
  const parts = text(relative).split("/");
  valid(!/[\\:]/.test(relative) && parts.length <= 64);
  let file = root;
  valid(
    parts.every(
      (part) => part && part !== "." && part !== ".." && part === part.trim(),
    ),
  );
  for (const part of parts) {
    file = path.join(file, part);
    const metadata = fs.lstatSync(file, { throwIfNoEntry: false });
    if (!metadata) return undefined;
    valid(!metadata.isSymbolicLink());
  }
  const stat = fs.statSync(file);
  valid(stat.isFile() && fs.realpathSync(file) === file);
  return { file, stat };
}

function load(root) {
  const location = fs.realpathSync(root);
  const source = readFile(location, ".local/ri-review.json");
  if (!source) return undefined;
  valid(source.stat.size <= 2_000_000);
  const result = JSON.parse(fs.readFileSync(source.file, "utf8"));
  const header = [
    text(result.decision) + " · " + text(result.revision),
    text(result.evidence),
    "Saved snapshot. Confirm the revision against the current checkout.",
  ];
  valid(
    Array.isArray(result.findings) &&
      result.findings.length <= 10000 &&
      Array.isArray(result.blockers ?? []),
  );
  for (const blocker of result.blockers ?? [])
    header.push("Blocker  " + text(blocker));
  const items = result.findings.map((entry) => {
    valid(
      ["error", "warning"].includes(entry.severity) &&
        Array.isArray(entry.tests) &&
        entry.tests.length <= 500,
    );
    const tests = entry.tests.map(text);
    const detail = tests.length ? "  ·  Checks  " + tests.join(", ") : "";
    const message =
      text(entry.requirement) + "  " + text(entry.message) + detail;
    if (
      entry.path === null &&
      entry.line === null &&
      entry.requirement === "UNASSIGNED"
    ) {
      return { message: "Packet finding  ·  " + message };
    }
    valid(
      Number.isSafeInteger(entry.line) &&
        entry.line > 0 &&
        entry.line <= 10_000_000,
    );
    const target = readFile(location, entry.path);
    if (!target || target.stat.mtimeMs > source.stat.mtimeMs) {
      const note = target ? "Source is newer" : "Source unavailable";
      return { message: note + "  ·  " + entry.path + "  ·  " + message };
    }
    return {
      // The editor may have opened a symlinked root (e.g. /var on macOS).
      // Check the canonical tree above, then keep the editor's URI identity.
      file: path.resolve(root, entry.path),
      line: entry.line,
      severity: entry.severity,
      requirement: entry.requirement,
      message,
    };
  });
  return { header, items };
}

function lines(report) {
  return [
    ...report.header,
    ...report.items.map((row) =>
      row.file
        ? row.file + ":" + row.line + ": " + row.severity + "  " + row.message
        : row.message,
    ),
  ];
}

module.exports = { load, lines };

if (require.main === module) {
  try {
    const report = load(process.cwd());
    if (!report) throw new Error("No snapshot");
    process.stdout.write(lines(report).join("\n") + "\n");
    if (report.header[0].startsWith("BLOCK ")) process.exitCode = 1;
  } catch {
    process.stderr.write(
      "No valid local review. Run ./ri annotate and try again.\n",
    );
    process.exitCode = 2;
  }
}
