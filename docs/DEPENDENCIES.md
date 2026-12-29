# Dependency maintenance

The supported installation and container contract is Node 24, Python 3.13 and Java 21. Patch releases within these lines remain eligible for automated updates. Node 26 and Python 3.15 require a separate runtime migration with installation, packaging, recovery, Java, database, MCP and browser checks. They are deliberately deferred rather than implied to be supported by the current evidence.

Dependabot proposes weekly updates in bounded groups. The MCP transport packages `mcp` and `mcp-types` travel together because their versions are coupled. Docker proposals beyond Node 24 or Python 3.13 are excluded until that runtime contract is deliberately changed. This does not disable supported-line patch updates.

An update must pass the repository's `verify`, `recovery` and PR `merged-result` checks before merging. The required checks cover the exact source head and the proposed merge separately. Main runs repeat the applicable checks after merge. A clean package advisory lookup is a point-in-time result and does not certify runtime safety.

Historical evaluation inputs remain immutable. Current build metadata and transport checks describe the updated tools; archived POM and lock files retain the versions used for earlier observations. Do not reseal an old result against a new dependency or republish existing release assets as if they were retested.

The December 2026 maintenance review consolidates the compatible compiler, Surefire, Actions and paired MCP updates. The Node 26 and Python 3.15 proposals are closed as deferred runtime migrations, with this policy recording the reason. Future runtime work should open a focused PR and expand the compatibility evidence before changing this policy.

The esbuild 0.28 proposal is also deferred. Its rebuilt offline HTML differs from the bytes measured in the current v16 performance evidence, and the release-comparison gate correctly rejects that mismatch. Keep the tested 0.25.12 bundle and its measurements together until a focused bundler migration produces fresh performance evidence. Do not attach an old timing report to new HTML by changing its digest. Dependabot continues patch proposals within the selected line; minor/major line proposals are suppressed until that migration. The current npm advisory lookup reports no known esbuild finding; an actual security fix would require the same fresh-build validation rather than silently reusing old measurements.
