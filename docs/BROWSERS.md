# Browser verification

The demo needs Chromium. The release check runs every UI scenario on Chromium, Firefox and WebKit against the same production build. The [API-only receipt checks](../e2e/contracts.spec.ts) run once in a separate project. They use Playwright's HTTP client and do not open a page.

## Run the browser suite

Install the Python and Node dependencies from [Native setup](../README.md#native-setup) and make the PostgreSQL tools available on the PATH. From the checkout root, run the following commands as an ordinary user.

```sh
npx playwright install chromium firefox webkit --only-shell
sh verify.sh browsers
```

On Linux, use `npx playwright install --with-deps chromium firefox webkit --only-shell` when the system browser libraries are missing. The initial install requires package downloads. No hosted AI account or provider key is needed.

The runner builds a temporary copy, chooses loopback ports, starts PostgreSQL on a private socket and seeds the synthetic cases. It ignores inherited database settings. Practice decisions are written to the disposable database. No existing demo server is required.

## Interpret the results

The runner prints a directory under `.local/verification/`. In `summary.json`, `checks.playwright.counts` records executions and `checks.playwright.projects` separates the three engines from the API project. One UI scenario exercised on three engines contributes three executions. The runner compares filenames and test names across the engines, so even equal totals can fail if the scenarios differ. A missing project, skipped test, duplicate case or failed assertion also fails the run.

For failures, use the named engine in `playwright.log` and inspect the local `test-results/` attachments. Keep raw traces and screenshots private. After a fix, repeat the browser suite from a fresh seed.

- The [browser matrix](../playwright.browsers.config.ts) exercises keyboard navigation, small screens, approvals, evidence downloads, replay and failed requests. On macOS the keyboard test uses Option+Tab in WebKit to reach the next link. The verifier creates a disposable application data directory for Firefox, following the [Playwright macOS profile discussion](https://github.com/microsoft/playwright/issues/42768).
- The [tour checks](../e2e/studio.spec.ts) open the portable HTML from a file URL, block HTTP and HTTPS, exercise the retry controls and read back the exported PDF. The [arena](../e2e/arena.spec.ts) and [engineering lab](../e2e/engineering.spec.ts) have separate cases.
- The [candidate collector](../collect.py) still uses its original Chromium evidence contract. The three browser checks and six API checks produce the nine-check release example. Running the wider regression suite does not inflate that result.
- The separate automated axe and contrast checks run in Chromium during full verification. Engine and viewport tests do not establish behavior on physical devices or with a screen reader.

Both `sh verify.sh full` and the workflow's `sh verify.sh ci` include this browser suite. See the [verification guide](VERIFY.md) for the remaining dependencies and checks.
