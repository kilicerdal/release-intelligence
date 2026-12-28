/** Optional installed-editor smoke test with no changes to the user's profile. */
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "interop-editor-"));
const workspace = path.join(tmp, "synthetic");
const profile = path.join(tmp, "profile");
fs.mkdirSync(path.join(workspace, ".local"), { recursive: true });
fs.mkdirSync(path.join(profile, "User"), { recursive: true });
fs.writeFileSync(
  path.join(profile, "User", "settings.json"),
  JSON.stringify({
    "telemetry.telemetryLevel": "off",
    "extensions.autoCheckUpdates": false,
    "extensions.autoUpdate": false,
    "update.mode": "none",
  }),
);
fs.writeFileSync(path.join(workspace, "Payment.java"), "class Payment {\n}\n");
fs.writeFileSync(
  path.join(workspace, ".local", "ri-review.json"),
  JSON.stringify({
    revision: "synthetic",
    evidence: "A controlled editor test",
    decision: "BLOCK",
    findings: [
      {
        path: "Payment.java",
        line: 2,
        message: "Unaudited refund",
        requirement: "PAY-21",
        severity: "error",
        tests: ["RefundTest::split"],
      },
    ],
  }),
);

const outcome = spawnSync(
  "code",
  [
    "--new-window",
    "--wait",
    "--skip-welcome",
    "--skip-release-notes",
    "--disable-extensions",
    "--user-data-dir=" + profile,
    "--extensions-dir=" + path.join(tmp, "extensions"),
    "--extensionDevelopmentPath=" + __dirname,
    "--extensionTestsPath=" + path.join(__dirname, "smoke.cjs"),
    workspace,
  ],
  { stdio: "inherit", timeout: 60000 },
);
if (outcome.error) throw outcome.error;
const proof = path.join(workspace, ".local", "editor-check.txt");
if (
  outcome.status !== 0 ||
  !fs.existsSync(proof) ||
  fs.readFileSync(proof, "utf8") !== "PAY-21 matched"
) {
  throw new Error("VS Code did not confirm the diagnostic");
}
console.log("VS Code confirmed the diagnostic, line and suggested check.");
