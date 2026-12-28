const vscode = require("vscode");
const { load, lines } = require("./report.cjs");

function activate(context) {
  const diagnostics = vscode.languages.createDiagnosticCollection(
    "release-intelligence",
  );
  const channel = vscode.window.createOutputChannel("Release Intelligence");
  function refresh(show = false) {
    diagnostics.clear();
    channel.clear();
    const byPath = new Map();
    let found = 0;
    for (const folder of vscode.workspace.workspaceFolders ?? []) {
      if (folder.uri.scheme !== "file") continue;
      try {
        const packet = load(folder.uri.fsPath);
        if (!packet) continue;
        found++;
        channel.appendLine("Workspace  " + folder.name);
        channel.appendLine(lines(packet).join("\n"));
        for (const row of packet.items) {
          if (!row.file) continue;
          const range = new vscode.Range(row.line - 1, 0, row.line - 1, 1);
          const item = new vscode.Diagnostic(
            range,
            row.message,
            row.severity === "error"
              ? vscode.DiagnosticSeverity.Error
              : vscode.DiagnosticSeverity.Warning,
          );
          item.source = "Release Intelligence";
          item.code = row.requirement;
          if (!byPath.has(row.file)) byPath.set(row.file, []);
          byPath.get(row.file).push(item);
        }
      } catch {
        channel.appendLine(
          folder.name + "  ·  Invalid or unreadable snapshot.",
        );
      }
    }
    for (const [file, values] of byPath) {
      diagnostics.set(vscode.Uri.file(file), values);
    }
    if (!found) {
      channel.appendLine(
        "Use ./ri annotate in the workspace root to create a decision.",
      );
    }
    if (show) channel.show(true);
  }

  const watcher = vscode.workspace.createFileSystemWatcher(
    "**/.local/ri-review.json",
  );
  context.subscriptions.push(
    diagnostics,
    channel,
    watcher,
    watcher.onDidCreate(() => refresh()),
    watcher.onDidChange(() => refresh()),
    watcher.onDidDelete(() => refresh()),
    vscode.workspace.onDidChangeWorkspaceFolders(() => refresh()),
    vscode.workspace.onDidSaveTextDocument((doc) => {
      if (diagnostics.get(doc.uri)) refresh();
    }),
    vscode.commands.registerCommand("releaseIntelligence.review", () =>
      refresh(true),
    ),
  );
  refresh();
}

module.exports = { activate };
