# Operating the local lab

For the v2 workbench, Java importer, read-only GitHub refresh and private review exports, see [the release guide](V2.md). The optional wake-up transport was verified on a disposable loopback Redis server using `sh scripts/redis-smoke.sh` with redis-server on PATH. The [container launcher](#container-option) uses a separate database volume.

## Start and update

Use [the setup instructions](../README.md). All shell commands assume the project root. The main scripts use .venv, the pinned Node dependencies and PostgreSQL 17 binaries. Use localhost only. PostgreSQL stores its native cluster under `.local/pg` and listens on a private Unix socket. The sample accounts are in-memory and reset with the API. Evidence and decisions survive a restart.

- First production start · `sh scripts/start.sh --seed`
- Resume saved work · `sh scripts/start.sh`
- Seed new candidates with both services already running · `sh scripts/demo.sh`
- Start development in separate terminals · `sh db.sh`, `.venv/bin/uvicorn server:app --port 8114`, `npm run dev`
- Run [isolated verification](VERIFY.md) · `sh verify.sh quick` or `sh verify.sh full`
- Stop the listeners with Ctrl+C in their terminal. Stop the private database with `sh db.sh stop`.

The project ignores the generic `DATABASE_URL`. The default private socket works without a database variable. To deliberately choose an existing **dedicated Release Intelligence database**, set `RI_DATABASE_URL` with an explicit host, database and user. The launcher applies schema changes and seeding writes synthetic examples there. Compose supplies its own dedicated target. Unset `RI_DATABASE_URL` to return to the default socket. The verification runner drops both settings.

Use `RI_API_PORT` at build and start time to change the API port, and `RI_WEB_PORT` at startup for the website. Rebuild when changing the API port so the production rewrite follows the intended service.

The collector checks a fingerprint at API startup and after the tests. Restart the API when those inputs change. The seven-day review window is a demo policy. Recollect expired evidence. A run with a clock more than five minutes in the future is also withheld. Historical snapshots retain their initial assessment when available. A damaged snapshot is never used for approval.

## Startup checks and recovery

The native and container launchers print [Release decision](http://127.0.0.1:3000/decision) first, followed by the [five-minute guide](http://127.0.0.1:3000/start). Use the port shown in the terminal.

Run `./ri doctor` before starting a native demo. Before installing dependencies use `python3 scripts/doctor.py`. Both inspect directory conflicts, test whether the selected loopback ports can be bound, and compare the built API route with the requested port. They send no network requests. The checks do not reserve ports. Recheck after a port conflict. A running demo will occupy its own ports. For disposable verification, `./ri doctor --full --isolated` checks the toolchain without testing this checkout’s saved build, native database paths or listener availability.

| Symptom | Recovery |
| --- | --- |
| The web port is in use | Resume the running demo or choose another port with `RI_WEB_PORT=3900 sh scripts/start.sh --seed`. This does not require a rebuild. |
| The API port is in use, or the built route points elsewhere | Choose an unused API port. Set `export RI_API_PORT=8214` before running `npm run build`, `./ri doctor` and `sh scripts/start.sh --seed` in the same shell. Keep the web port different. |
| A long checkout path would exceed the socket length limit | The [database helper](../scripts/localdb.py) automatically uses an owner-only socket directory under `/tmp` for names exceeding 103 bytes or containing a comma. This directory is specific to the user and resolved checkout. Data remains under `.local/pg`. Stop the database before moving the checkout. |
| A build or seeding step was interrupted | Repeat `sh scripts/start.sh --seed`. The [launcher](../scripts/dashboard.py) retries an interrupted launcher build. It clears readiness and stops its owned listeners on failure or a normal interrupt. Previously committed examples remain available. Seeding again creates additional runs. |
| An unrecognized or inaccessible database folder blocks startup | Preserve the existing directory. Check its ownership, permissions and `PG_VERSION` before retrying. The helper initializes a new cluster in a temporary sibling directory and moves it into place only after success. It refuses to overwrite unknown files. |

The [startup diagnostics tests](../tests/test_setup12.py) run in quick mode. The [native restart test](../tests/test_native12.py) uses real PostgreSQL with disposable loopback stand-ins for deterministic interruptions. Full verification also starts the real application and runs its browser tests separately.

## Optional review permissions

The default mode is deliberately frictionless for a single-user local demonstration. Names are self-reported. Before sharing a machine, stop the app and create an access file. These example commands print each generated password once. Keep them in a password manager. The script stores only digests of random credentials under .local. Never put these secrets into a commit, chat or recording.

```sh
.venv/bin/python operations.py user qa-lead reviewer northstar parcel
.venv/bin/python operations.py user observer reader parcel
RI_ACCESS_FILE="$PWD/.local/access.json" sh scripts/start.sh
```

HTTP Basic credentials control assessment, artifacts and decisions. Use only on the loopback demo. Supplying an explicit access file enables this mode. It is not a production SSO solution. Static benchmark material and the fictional account sandbox are public to the local listener. A reader cannot record a decision. A reviewer cannot use another name. The API checks project visibility even when the run ID is supplied directly.

Decisions append to a run. Concurrent edits, newer candidates, diagnostic runs and invalid evidence block submission. A hold needs a rationale. An override also requires explicit acceptance and a follow-up owner and action, captured as text. The server records the previous decision ID, policy, evidence fingerprint, manifest hash and open finding names. This API offers no update or deletion of decisions. The database owner remains trusted.

## Model and worker

The advisory model runs on 127.0.0.1:11434. The direct command is `.venv/bin/python analyst.py`. For a background job use the following commands.

```sh
.venv/bin/python worker.py enqueue
.venv/bin/python worker.py once
```

Use `listen` in a dedicated terminal for continuous polling. When Redis is available on localhost, set RI_REDIS=1 for both processes to enable wake-ups. PostgreSQL owns job state. Workers claim with row locks, skip concurrent claims and reclaim jobs after ten minutes. Re-enqueuing recovers a failed job. A stored recommendation avoids another generation for that queue item. Only current green Northstar candidates with a critical gap are eligible. The graph persists its validated result and stage list, not a resumable inference session. Decisions are a separate human step. The UI runs without a model. Remote providers and remote tracing are disabled in the included adapter.

## Onboard another project

Use [Parcel](../examples/parcel/project.json) as the contract for one changed file, one route and a single pytest suite. Place the changed source and before.txt alongside the project file. Set the requirement IDs, expected test names, repository display details and pytest classname. Capture the actual request route via record_property. The importer does not execute the project. For the bundled Parcel example, `.venv/bin/python -m assurance.runner parcel` runs the suite and records complete failures as well as interruptions. Use the commands below only when importing a separately produced, verified report. Run tests separately in a trusted checkout.

```sh
.venv/bin/python -m pytest examples/parcel -q -o junit_family=xunit1 --junitxml=.local/parcel.xml
.venv/bin/python onboarding.py examples/parcel/project.json .local/parcel.xml parcel-review-001
```

Reusing the same project, delivery ID and content returns the same record. Reusing a delivery ID for changed evidence fails. The importer masks common email and credential-like text patterns in external XML and diffs. Configuration, Northstar logs, browser traces and GitHub payloads are trusted inputs. Pattern-based redaction is incomplete. Never ingest real secrets or customer data. Keep .local out of version control.

## Retention and recovery

```sh
.venv/bin/python operations.py retention 30
.venv/bin/python recover.py
```

Retention defaults to a preview. Explicitly adding --apply removes eligible archived artifact bytes, per-test results, diffs and recommendations, while preserving run metadata. Runs with decisions, pending jobs and current candidates are excluded. This is not a complete privacy erasure workflow. Portable bundles, backups and local files have independent lifetimes. No scheduled cleanup is enabled.

The restore drill exports a consistent snapshot of the private database to .local/backups, creates a disposable cluster under /tmp, restores there and compares the stored tables, review index and artifact checksums. It never overwrites the primary database. Use --serve to keep the isolated copy on port 8120 for the walkthrough. Stop the process with Ctrl+C to shut down the temporary cluster. Keep dumps private. A verified drill is not a backup rotation policy.

## Record the walkthrough

Use a fresh seeded database with one accepted local model recommendation. Start the isolated restored API using `.venv/bin/python recover.py --serve` and a production web server using `npm run start -- -p 3010`. Then run `node scripts/tour.cjs` and `.venv/bin/python scripts/render.py`. The script routes browser API requests to the restored copy, records a fictional hold, and captures the dashboard with timed captions. The renderer writes an H.264 MP4 and chapter text to showcase and checks the whole file can be decoded. Use a new restore per take. For screenshots alone use `node scripts/gallery.cjs` against the primary app on port 3000.

## Container option

### Guided start

From the project root run `sh scripts/docker-demo.sh`. This helper uses the separate Compose project `release-intelligence-demo`. It creates a random database password once under `.local/compose/db-password` and reuses it on subsequent starts. Keep this file with the local checkout and out of source control. The records live in the `release-intelligence-demo_records` Docker volume. Preserve the password file as long as you use that volume. If the volume exists and its password is missing, the helper stops before making changes.

```sh
RI_DASHBOARD_PORT=3900 sh scripts/docker-demo.sh
sh scripts/docker-demo.sh status
sh scripts/docker-demo.sh stop
```

The first command is an alternative launch when port 3000 is occupied. Use the printed address. Stopping retains the database. Starting new containers seeds fresh examples, so older decisions remain associated with their own runs. The password is only for the internal database. The dashboard remains a single-user loopback demo.

### Manual Compose setup

This alternative uses a different Compose project and database. Use either the helper or these commands for the same walkthrough. Run this from the repository root on a host with Docker and the Compose plugin. For a new volume only, create a local test password with `export RI_DB_PASSWORD="$(openssl rand -hex 24)"`. Keep it private and reuse it with the same database volume. Set `RI_DASHBOARD_PORT` if 3000 is occupied.

```sh
docker compose up --build --wait
docker compose ps
```

Open [Release decision](http://127.0.0.1:3000/decision) or [the lab](http://127.0.0.1:3000/lab) on the selected port. The dashboard health check waits for the seed and the API. A fresh assessment should show nine green tests and **Needs review**. The database stays on the internal network. The dashboard binds to the loopback interface. The optional local model service runs outside this configuration.

Run `docker compose down` to stop this project while keeping the volume. A later startup seeds new runs. A clean Colima build and the application health check were exercised for [v4.1](V41_VERIFICATION.md).

### Verify startup and restart in isolation

From a trusted checkout after [native setup](../README.md#native-setup), use a local Docker engine with a Unix socket, Buildx and Compose supporting `up --wait --wait-timeout`. Allow network access for public images and build dependencies. This exercise makes no model calls.

```sh
.venv/bin/python -m scripts.compose_review
```

The [integration check](../scripts/compose_review.py) creates an isolated project with a random name, an ephemeral loopback port and a private database password held in memory. It builds the dashboard, runs the image's own startup command and waits for both health checks. It checks the decision and challenge pages, compares the API revision with the source and reads a valid seeded assessment from PostgreSQL.

The check then takes down both containers and starts fresh ones with the same volume. It verifies that a **new** assessment is current and that the **original** assessment is still readable as an archived record. Teardown removes the test project's containers, volume, network and locally named image even after a failed probe. Existing demo projects and their password files stay separate. Docker can retain shared base images and build cache.

The terminal reports only the result or failed phase. Keep Docker diagnostics private. A timeout, failed probe or incomplete teardown fails the check. The [offline contract tests](../scripts/check_compose.py) exercise failure handling and isolation without starting Docker. Only a successful real run earns runtime credit in a [merge review](WORKFLOWS15.md).
