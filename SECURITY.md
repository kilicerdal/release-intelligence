# Reporting a security concern

Release Intelligence is a local demonstration with synthetic accounts, a fictional payment provider and a human review log. Run it on loopback with disposable data. The default demo accepts self-reported names. A review receipt records a decision in the local database and does not grant deployment authority.

## Send a private report

Use the repository’s **Security → Report a vulnerability** option if available. If that option is missing, request a private contact from the maintainer without describing the issue publicly. Keep the technical details private until a channel is agreed. Never include secrets, real account data, private repositories or a full browser trace.

Include the version or commit, which demo setup you used, the smallest synthetic example, expected and observed behavior, and the possible impact. The most important boundaries are evidence integrity, reviewer permissions, local data separation and access to the read-only assistant.

## Scope and handling

The current release candidate on the default branch is the maintenance target. Historical fixtures and verification records are retained for reproducibility. Report any issue in the current code that consumes them.

A maintainer should reproduce a report in an isolated demo, limit access to the details, add a regression test and coordinate disclosure with the reporter. No public service, support contract or guaranteed response time is offered.

Read [the operating guide](docs/OPERATIONS.md) before enabling shared review access. Keep credentials, database copies, raw requests, Playwright traces, local receipts and reviewer exports outside version control. The public examples use fictional identities.
