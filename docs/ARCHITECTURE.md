# Release Intelligence · Architecture white paper

**Erdal Kilic · v8.4 · Engineering review**

[v10 companion study](V10.md) covers bounded replay, test execution, migration recovery, Git evidence and AI claim verification. This paper preserves the v8.4 gate comparison.

## Abstract

A test suite can confirm two HTTP successes and miss a payment that exceeds its principal. A reference build can share the same accounting error as the build under review. Release Intelligence separates three questions. What did a test actually exercise? What should have happened? What authority does that evidence confer on the release decision?

This paper follows one refund through the system, then tests the design against its own previous implementation. The application is a local decision-support and testing project. All payment examples use synthetic data. No route connects to a bank or deploys a release.

[Reproduce the comparison](../scripts/replay_gap.py) · [Run the guided case](FIVE_MINUTES.md) · [Inspect the decision rules](../assurance/rollout/policy.py)

## 1. System boundaries

```mermaid
flowchart TB
    subgraph Inputs
      A[Local runner and evidence ZIP]
      B[Git diff and JUnit]
      C[Synthetic orders]
      D[Recorded model replies]
    end
    A --> E[Artifact identity and inventory]
    B --> F[Trusted path and assertion map]
    E --> G[Assessment and review history]
    F --> G
    G <--> H[(PostgreSQL)]
    C --> I[Stable and trial services]
    C --> J[Independent credit contract]
    I --> K[Per-order comparison]
    J --> K
    K --> L[Wave policy and CLI]
    D --> M[Schema and answer checks]
    G --> N[FastAPI and Next.js]
    L --> O[Versioned JSON evidence]
    M --> O
    O --> N
    O --> P[Single-file incident exercise]
    N --> Q[Reviewer decision and report]
    P --> Q
```

The live assessment, saved demonstrations and local command line have different responsibilities. The [dashboard](../app/release.tsx) can request stored assessments through the API. The [incident room](../app/incident/Incident.tsx) uses measured JSON and page-local choices. Opening a new incident tab starts a new decision. The [offline entry point](../demo/studio-entry.tsx) packages a subset of the interface, including the same incident implementation and a copy of the library notices. A browser running the offline exercise never needs a database.

| Boundary | Trusted input | Checked at the boundary | Remaining uncertainty |
| --- | --- | --- | --- |
| Candidate archive | Expected inventory and checkout identity | [File set, observations and revision](../artifacts.py) | Test code can assert the wrong behavior. |
| Imported build | Independently reviewed requirement map | [JUnit identities, dispositions, totals and affected paths](../assurance/intake/evidence.py) | XML alone cannot establish who executed it. |
| Refund experiment | Principal, ordered requests and the specified schedule | [Expected statuses and every credit](../assurance/rollout/oracle.py) | A real scheduler can choose other legal orders. |
| AI panel | Registered cases and a separate answer sheet | [First response, evidence citation and integer value](../assurance/blind/scoring.py) | A correct value does not imply a safe recommendation. |
| Distribution | Reviewed paths, bytes and file modes | [ZIP manifest and Git comparison](../scripts/package_release.py) | An unsigned local receipt cannot establish hosted provenance. |

## 2. Trace a failing payment

Order 240 starts with 10,000 cents. Worker A asks for 6,000 and B for 5,000. In the failing interleaving both read 10,000 before either posts. Each request looks affordable. Together the postings exceed the captured payment by 1,000 cents.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Refund ledger
    participant B as Worker B
    A->>L: Read remaining principal
    L-->>A: 10000
    B->>L: Read remaining principal
    L-->>B: 10000
    A->>L: Post 6000
    L-->>A: HTTP 200
    alt Candidate uses stale read
        B->>L: Post 5000
        L-->>B: HTTP 200, total 11000
    else Repair checks under the write boundary
        B->>L: Request 5000 against remaining 4000
        L-->>B: HTTP 409, total 6000
    end
```

The [threaded experiment](../assurance/forensics/payments.py) considers legal serializations. In the deterministic [rollout](../assurance/rollout/__init__.py), A writes first. A single expected sequence would be an invalid oracle if the service could freely choose either order. The laboratory fixes the schedule so the same rare cohort appears in every version.

Let P be principal in integer cents, C the ordered list of approved credits and r the next request. Accept when r is positive and `sum(C) + r <= P`. On acceptance append r and emit 200. Otherwise emit 409 without changing C. The service tracks remaining balance. The independent oracle reconstructs the approved prefix from input. It never calls the service or reads a build label. A replay passes only when **both** the reference and the trial agree with the expected status sequence and credit sequence.

The contract catches errors that aggregate conservation cannot. A $60 and $40 split must post twice. A $60 and $40.01 split must post once. Moving one cent from one posting to another preserves the sum and violates the ordered credit contract. Equal amounts exchanged without a posting ID remain indistinguishable.

## 3. A controlled comparison with the original gate

Run `.venv/bin/python -m scripts.replay_gap`. The [comparison](../scripts/replay_gap.py) imports two preserved first-party modules after verifying their fingerprints. It applies one intervention at a time to the reference and the repair. Each run includes 10,000 orders. A digest over request identity, amounts, scheduling flags and outputs must agree across the two implementations. The intervention defines the labels independently of either gate.

| Shared change | Affected orders per run | v8.0 missed | v8.4 missed | v8.4 false alarms |
| --- | ---: | ---: | ---: | ---: |
| None | 0 | 0 | 0 | 0 |
| Omit second credit | 4,990 | 4,990 | 0 | 0 |
| Repeat second credit | 4,990 | 0 | 0 | 0 |
| Reverse two credits | 4,990 | 4,990 | 0 | 0 |
| Move one cent between credits | 4,990 | 4,990 | 0 | 0 |

[Machine-readable comparison](../evaluation/v8.4/gate-comparison.json) · [Regression test](../tests/test_distribution.py)

The omission removes $253,274.10 in simulated credits. Both old implementations agree and nothing exceeds principal. Duplication is an important positive control because the older check already caught it. The four interventions reuse the same workload. Adding their affected orders together would overstate the number of distinct orders. This experiment demonstrates a real defect in the previous gate under injected conditions. It estimates no real-world failure frequency.

## 4. From a discrepancy to a decision

The replay inspects cumulative waves of 1%, 5%, 10%, 25%, 50% and 100%. A clean wave with only sequential orders lacks coverage of concurrent requests. It remains under observation. One discrepant order pauses the release. At 5%, one of 500 orders fails in the candidate. The affected cohort has one failure in one observation. An aggregate 1% alert would miss that signal. Full exposure is a counterfactual simulation after the pause.

The [policy](../assurance/rollout/policy.py) separates findings from process control. The default CLI returns an analysis for inspection. In [enforcement mode](COMMANDS.md), a block exits 1, invalid input exits 2, and unresolved or unauthenticated evidence exits 3. Only a clear synthetic comparison exits 0. An external project can demonstrate mapped checks passing without asserting that a pipeline ran the right checkout. The [library integration](../examples/library/README.md) exercises both outcomes with actual Maven reports.

The [qualification suite](../assurance/rollout/qualification.py) compares decisions with known seeded order identities. It measures order-level errors and distinct defect escapes separately. [Property tests](../tests/test_rollout_oracle.py) vary the principal, request sequence and schedule. [Mutation tests](../tests/test_rollout_qualification.py) check whether changing a governing condition changes an observed verdict. Passing these checks establishes sensitivity to the mutations in this suite.

## 5. State, recovery and reporting

The [database schema](../schema.sql) separates analyses, decisions, artifacts, work queues and intake events. A stored review has a different lifetime from an unsaved incident-room choice. [Intake](INTAKE.md) exercises stale approvals and reconstruction from prior events. [Recovery verification](VERIFY.md) uses disposable services and isolates the demonstration data.

Rolling back a service changes future execution. It cannot undo a posted credit. The simulation checks correction identity and residual amounts, rejects foreign or duplicate postings and repeats reconciliation to demonstrate idempotence. This journal corrects excess over the cap. Missing money and misordered entries require separate investigation. The [PostgreSQL ledger drills](LEDGER.md) cover worker crashes and retries independently of the deterministic refund experiment.

The [report model](../app/incident/model.ts) keeps the release decision, selected checks and hypothetical rollout apart. Executive, engineering and QA exports share the same underlying amounts. A held candidate yields no customer exposure. A blank decision has no assigned outcome. The [handoff tests](../e2e/incident-handoff.spec.ts) inspect the files a reviewer actually receives.

## 6. AI evidence and its limits

Model replies remain untrusted data. The [holdout](BLIND84.md) froze the protocol, constructed 54 scenarios and separately sealed the expected outcomes. The scorer retains every initial reply, including invalid responses. The model never controls the release gate. In case T38520, the larger model computed 881 cents and still approved an observed 880 cents. Arithmetic, evidence citation and action therefore need separate checks.

Generated tests also require independent evaluation. The refund template is run against three versions and corrupted outputs. The older model-authored specifications are interpreted under a restricted schema and evaluated on fresh simulated accounts. Template validation of exported Java and TypeScript checks structure and expected literals. It does not execute every possible generated project.

## 7. How to challenge the design

1. Run [the gate comparison](../scripts/replay_gap.py), then inspect the archived and current failure lists for the unchanged and duplication controls.
2. Replay [the library example](../examples/library/README.md). Omit a required test from a copy of its sanitized packet and confirm that the missing evidence blocks.
3. Check [the study transcripts](BLIND84.md) against the sealed answers. Recalculate false approvals with the invalid replies visible.
4. Use [the release checklist](V84.md) to repeat the test suite from the proposed ZIP. Keep the checksum alongside the results.

The central design choice is to preserve enough evidence to dispute the verdict. A passing test count alone cannot answer any of these four challenges.
