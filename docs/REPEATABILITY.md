# Can the first edit survive a delayed focus change?

A [hosted WebKit timeout](https://github.com/kilicerdal/release-intelligence/actions/runs/52349970192) stopped at an assertion about missing JUnit evidence. The failed assertion tells us where the test waited. It cannot tell us which earlier interaction went wrong. A separate local review also timed out while filtering the review queue.

This experiment asks two narrower questions. Can we reproduce a lost first edit with the original navigation code? Can a slower search replace the result of a newer one?

## Recorded observations

The [local replay](../evaluation/publication/repeatability.json) used WebKit 27.2 at 390 × 844 pixels. Every trial opened a fresh browser context. Each group had six trials with no retries.

| Journey | Controlled condition | Result |
| --- | --- | --- |
| Evidence intake | Original deferred heading focus | The heading took focus and the field kept **0 of 6** edits. |
| Evidence intake | Current synchronous heading focus | The field kept **6 of 6** edits. All six previews reported the missing check. |
| Review queue | One search at a time | **6 of 6** matched and restored the correct review. |
| Review queue | Two groups of three simultaneous searches | **6 of 6** matched and restored the correct review. |
| Review queue | Older empty result delivered after a newer match | **6 of 6** matched and restored the correct review. |

**What this supports.** The former heading behavior can steal the first edit. The original hosted cause and the separate review queue timeout remain unconfirmed. These 30 trials are separate from the release test totals. They exercise chosen schedules and cannot establish a production failure rate.

In development, one batch with free-running animation frames differed from the expected intake results. The early harness stopped without retaining the unexpected row. The recorded comparison below fixes the order of field selection and pending callbacks so both builds face the same condition.

## Inspect the comparison

- **First edit.** Both production builds start with the same synthetic seed. In the control, the [supervisor](../scripts/repeatability.py) replaces only the intake navigation methods in a temporary copy. The entire resulting file must match the SHA-256 of the [original component](https://github.com/kilicerdal/release-intelligence/blob/ea22799009729cde941db331a19606b2c14cac43/app/intake/Intake.tsx). The second build uses the [current component](../app/intake/Intake.tsx).
- **Input and warning.** On the click that opens the mapping form, the [driver](../scripts/repeatability.cjs) temporarily queues animation frame requests. It selects the first enabled mapping field at insertion, confirms focus, restores native scheduling and lets the queued callbacks run. After two frames it types into the active control without selecting the field again. A lost edit ends that trial before submission, so its warning is `null`. A retained edit must reach the API and produce the expected missing-evidence warning on screen.
- **Release identity.** The queue uses the real local API and PostgreSQL data. Each search must return one result. The selected link must carry its run ID and search term. Reloading must preserve both the selection and the parcel heading.
- **Scheduling.** In each parallel group three browser requests wait at a barrier before forwarding. Server execution can still serialize. In each reordered trial the driver holds an empty API response until the newer parcel link appears, delivers the original empty response and checks the link again. No synthetic response replaces the API result.

## Repeat locally

The fast check reads the saved JSON, verifies the source fingerprints, checks every observation and rejects missing, duplicated or changed rows. It runs during the launch checks. The original recording predates the failure journal. Its exact file digest identifies the two earlier collection scripts. The check still requires the application files to match. New runs must identify the current scripts as well. Use the repository's Python environment from [native setup](../README.md#native-setup).

```sh
.venv/bin/python -m scripts.repeatability
.venv/bin/python -m scripts.repeatability_checks
```

For a new observation set, install the [verification prerequisites](VERIFY.md) including WebKit and Chromium. Run these commands from the repository root. Choose an unused output path.

```sh
mkdir -p .local
.venv/bin/python -m scripts.repeatability --run --out .local/webkit-replay.json
.venv/bin/python -m scripts.repeatability --check .local/webkit-replay.json
```

The full experiment uses two temporary production builds, separate private PostgreSQL clusters and loopback ports. It requires no Git history, hosted service or model account. Each browser batch has a three-minute limit. The supervisor writes the requested output only after it validates all 30 observations. It refuses to overwrite an existing file.

## Inspect an unexpected result

If a batch fails, times out or gives an unexpected result, the command exits unsuccessfully and prints the path to a new owner-only report under `.local/webkit-failures/`. Keep this file private. The report includes the source fingerprints, available browser versions, failure reason and observations the driver flushed before it stopped. It excludes raw errors, page text, URLs, report contents, database IDs, screenshots and traces. An abrupt machine shutdown or forced termination of the supervisor can prevent the report from being written.

Read `reason` and `build` first. In a `ri-webkit-failure-2` report, `drivers.deferred` and `drivers.current` describe the Node processes that ran the original and current builds. A build has an entry only if the supervisor attempted to launch its driver. Setup can fail before either driver starts.

| Driver field | How to read it |
| --- | --- |
| `status` | `exit` or `signal` describes an ordinary process exit or signal termination. `timeout` and `interrupted` explain why the supervisor stopped waiting. `launch-failed` and `wait-failed` identify a local process error. |
| `exitCode` and `signal` | The operating system reports an exit code or a signal number. The other field is `null`. Both are `null` if no result is available. An exit code of 137 alone cannot establish that signal 9 killed the driver. |
| `elapsedMs` and `timeoutMs` | A monotonic clock measures time from the launch attempt through process cleanup. The wait limit is 180,000 ms. A timeout can coincide with a normal exit, so use `status` to identify the timeout. |
| `stream` | `finished` means the driver sent its closing event. `partial` means the stream ended earlier. `empty` means no events arrived. `invalid` means the supervisor could not read or validate an event. Earlier validated observations are retained. |

An exit code of zero can accompany an incomplete stream or an unexpected observation. The process result describes the driver, and the trial results describe the application. Locate a trial by `arm` and `trial`. Each observation carries its last phase and a state.

| State | What the driver recorded |
| --- | --- |
| `complete` | The trial returned its observations. This says nothing about whether the batch passed. |
| `unexpected` | The first completed result that disagreed with the required outcome. Inspect its recorded values. |
| `failed` | The driver reported a failure during this phase. Earlier fields can still explain what happened. |
| `partial` | A trial started but supplied no final result. This can include other clients at the same barrier. |

A missing value means the driver did not record it. A missing trial has no observed outcome. The private report always has `passed` set to `false` and cannot serve as passing input to `--check`. Keep the first report when repeating a run. The earlier uncontrolled observation cannot be reconstructed from this new instrumentation.
