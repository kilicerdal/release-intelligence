/** Runs inside a disposable VS Code extension test host against a synthetic checkout. */
const vscode = require("vscode");
const assert = require("node:assert/strict");

exports.run = async function () {
  const folder = vscode.workspace.workspaceFolders[0];
  const source = vscode.Uri.joinPath(folder.uri, "Payment.java");
  await vscode.commands.executeCommand("releaseIntelligence.review");
  for (let i = 0; i < 50; i += 1) {
    const match = vscode.languages
      .getDiagnostics(source)
      .find((diagnostic) => diagnostic.source === "Release Intelligence");
    if (match) {
      assert.equal(match.code, "PAY-21");
      assert.equal(match.range.start.line, 1);
      assert.equal(match.severity, vscode.DiagnosticSeverity.Error);
      assert.match(match.message, /RefundTest::split/);
      await vscode.workspace.fs.writeFile(
        vscode.Uri.joinPath(folder.uri, ".local", "editor-check.txt"),
        Buffer.from("PAY-21 matched"),
      );
      console.log("Release Intelligence VS Code diagnostics confirmed");
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  assert.fail("Missing Release Intelligence diagnostic");
};
