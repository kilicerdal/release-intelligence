# Follow a payment across runtimes

Two receipts belong to different accounts. One shows $60, the other $40. The total still reads $100 after a display bug switches the amounts. Can a release check tell whether the error appeared in the API or in the browser?

The [recorded execution](../assurance/interop/observation.json) keeps the synthetic rows and the first boundary at which each fault appeared. The [study](../assurance/interop/study.py) recreates every observation locally. A passed challenge means its controls behaved as expected. It does not clear a live release.

## Replay the study

Use the [project setup](../README.md) with Python, PostgreSQL, Node, Playwright Chromium, JDK 21 and Maven. Add Gradle 8.14.3 on `PATH` to compare both Java builders. The first build can download pinned dependencies from Maven Central. No API credentials are used.

```sh
sh db.sh
.venv/bin/python -m assurance.interop verify
.venv/bin/python -m assurance.interop verify --gradle
.venv/bin/python -m pytest -q tests/test_interop.py
```

The second replay requires Gradle. Both use unique temporary build directories. The checks compare the results with the saved observation. Only a deliberate `record` in place of `verify` replaces that file.

| Check | Controlled experiment | Evidence to inspect |
| --- | --- | --- |
| 19 · JVM compatibility | Compile the [client](../integrations/sdk/Client.java) once. Replace the primitive `long` method with `Long`. Restore the original overload. | The unchanged binary reports `NoSuchMethodError` with the changed SDK and reads both IDs after repair. |
| 20 · Payment identity | Send IDs `9007199254740992` and `9007199254740993` from Java through Python, PostgreSQL and FastAPI into Chromium. | Converting to a JavaScript number produces the same visible ID twice. Preserving strings keeps both. |
| 21 · Refund limits | jqwik and Hypothesis each generate 2,000 triples. Compare remaining principal against an independently formulated sum. | Both valid and invalid amounts are exercised. The Java suite also checks overflow at the largest signed long. |
| 22 · Split refunds | Each engine checks 1,000 positive installment pairs in both orders. | The combined refund and the two-step operation must agree on whether **both** amounts fit. Partial posting after rejection is outside this property. |
| 23 · Row reconciliation | Swap amounts at the API, then independently in the [browser renderer](../integrations/receipts.cjs). | In both cases the displayed rows and totals match each other. Comparing each boundary separately identifies where the mistake occurred. |
| 24 · Event redelivery | [Stop a Python worker](../assurance/interop/events.py) after the SQLite commit and before acknowledging the event. Deliver it three more times. | The unprotected consumer records $100. An atomic event receipt and statement write keeps one $25 entry. The same ID with a changed payload is rejected. |

The database session uses a temporary table. FastAPI handles in-process requests. Playwright fulfills browser requests from the resulting JSON with every other route blocked. This verifies rendered text in a real browser under controlled transport. The event experiment uses a private SQLite file and simulated broker redelivery. It covers one crash boundary.

## Generate Maven and Gradle evidence

The [Maven](../integrations/java/pom.xml) and [Gradle](../integrations/java/build.gradle) examples contain native build hooks. From the project root, with the toolchain on `PATH`, run either build and inspect the resulting decision.

```sh
mvn -f integrations/java/pom.xml clean test
./ri analyze --packet integrations/java/target/ri/packet.json

gradle -p integrations/java clean test
./ri analyze --packet integrations/java/build/ri/packet.json
```

Each successful hook emits a compact `junit.xml`, an independent `map.json` and an intake `packet.json`. The revision fingerprints the Java sources. Before collection, the hook checks report timing, source continuity, jqwik seeds and actual check counts. Previous generated packets move aside on the next run. Inspect only the current output from a successful build.

One real integration failure shaped this design. Surefire counted two tests in a report containing three cases when the Jupiter boundary check and jqwik properties shared a class. Splitting the [boundary test](../integrations/java/src/test/java/ri/BoundaryTest.java) and the [property tests](../integrations/java/src/test/java/ri/RefundTest.java) preserved strict XML validation. The [adapter](../assurance/interop/build.py) translates three concrete naming differences between the runners. A collision, skipped case, incomplete run or changed seed fails verification.

Only normalized names and outcomes enter the packet. Logs, property values and machine paths stay in local build output. The packet describes this demonstration's fixed changed component and a sample workflow name. It proves neither hosted execution nor the origin of arbitrary imported XML. See [Evidence intake](INTAKE.md) for the general mapping workflow.

## Read a decision in VS Code

The [extension](../integrations/vscode/extension.cjs) reads the existing review in a trusted local workspace. It runs no shell commands. To try it from this checkout, start the extension development host with the workspace root open.

```sh
./ri annotate
code --new-window --extensionDevelopmentPath="$PWD/integrations/vscode" "$PWD"
```

Choose **Release Intelligence → Read Local Decision** from the command palette. The output shows the revision, evidence and blockers. In **Problems**, follow PAYMENT-482 to the changed line and inspect the suggested checks. Run `./ri annotate --base main --head repair` to refresh the simulation and clear that finding. The optional `node integrations/vscode/probe.cjs` command verifies the diagnostic, source line and check name inside an installed VS Code test host using an isolated temporary profile.

## Read the same decision in IntelliJ IDEA

This integration uses an [External Tools action](https://www.jetbrains.com/help/idea/settings-tools-external-tools.html). Generate a private descriptor with absolute paths to your installed Node executable and the trusted reader.

```sh
./ri annotate
.venv/bin/python integrations/intellij/configure.py > .local/ReleaseIntelligence.xml
node integrations/vscode/report.cjs
```

In **Settings → Tools → External Tools**, add a local tool named **Read local decision**. Copy the generated **COMMAND**, **PARAMETERS** and **WORKING_DIRECTORY** values into **Program**, **Arguments** and **Working directory** respectively. Use double quotes around the reader path represented by `&quot;` in the XML. Enable console output and add the filter `^$FILE_PATH$:$LINE$:.*`. Run the action from the project root. An absolute source link identifies the affected line. The reader exits with 1 for a block or 2 for missing or invalid input.

The automated test executes the generated action against a temporary checkout with spaces in its name and verifies the printed source link. The IntelliJ GUI itself has not been exercised.

Both integrations read only `.local/ri-review.json`. They reject malformed snapshots, traversal and symlinked paths. Findings without a responsible file stay in the output. A source file newer than the snapshot loses its link. Modification time is a hint. Confirm the revision manually for a real review, then regenerate the annotation after changing the checkout.
