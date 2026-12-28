# Integrate an independent Java test suite

This small circulation project has a Java 17 record, three JUnit Jupiter tests and a Maven build. Neither the application nor the tests import Release Intelligence. The due date for a library book falls on leap day. A change accidentally treats a book returned on that day as overdue.

## Reproduce both decisions

From the Release Intelligence root, install the [native prerequisites](../../README.md#native-setup) plus Git, Java 17 or later and Maven. Run the adapter once to populate a project-local Maven cache, or use the second command if the dependencies are already cached.

```sh
.venv/bin/python -m scripts.library --save
.venv/bin/python -m scripts.library --offline --save
```

The first command may download public Maven dependencies. Each run creates an isolated temporary Git repository, compiles two clean revisions and invokes the [CLI](../../docs/COMMANDS.md). The wrapper returns success **only when both expected outcomes occur**. It prints the location of four sanitized JSON files under a new ignored directory. Omit `--save` to discard them.

| Revision | Maven | Boundary assertion | Enforced result |
| --- | ---: | --- | --- |
| [Defect](versions/defective.java.txt) | 1 | `dueDayIsInclusive` fails | BLOCK, exit 1. Diagnostic at Loan.java line 7. |
| [Repair](src/main/java/library/Loan.java) | 0 | All three pass | MAPPED CHECKS PASSED, exit 3. Review execution identity. |

The [baseline](versions/baseline.java.txt) uses a strict date comparison. The defect negates “before” and includes equality. The repair uses “after”. The [tests](src/test/java/library/LoanTest.java) exercise the day before, the due date and the first late day. Both builds compare to the same baseline commit. Removing the first build directory forces Maven to regenerate the compiled classes and XML.

## Adapt the integration

1. Run `mvn -f examples/library/pom.xml test` to try the standalone repaired project. A normal Maven invocation uses your own cache.
2. Keep a reviewed [policy](policy.json) separate from the build output. Map repository-relative source paths to exact `classname::name` identities. The repository and workflow strings here are example identifiers.
3. Use the [adapter](../../scripts/library.py) as a reference. Parse fresh Surefire XML with [inventory](../../assurance/intake/evidence.py), retain every test identity and disposition, and discard system properties, logs and exception text. This example expects exactly one suite file. A multi-module build must aggregate all files and reject duplicate identities.
4. Bind the packet to the tested revision. From the project being reviewed, invoke the installed `ri annotate --packet PATH --base BASE --head HEAD --enforce` with actual commits. The CLI resolves the head, checks the packet revision, derives the changed files and writes the editor annotation. The first changed line is a navigation hint.
5. Treat exit 3 as a review hold. A matching commit string does not authenticate an XML report. Missing critical checks, unmapped source paths and failures block the release. The [intake guide](../../docs/INTAKE.md) covers the separate review workflow.

The disposable history goes away at the end of the run. To inspect a saved packet alone, use `./ri analyze --packet PATH --enforce` from the Release Intelligence root. The saved decision preserves the original Git line number. A packet-only analysis has no Git diff to reconstruct it.
