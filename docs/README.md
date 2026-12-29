# Choose your path

[v16.0.0 release guide](V160.md) · [Published v15.0.0 downloads](https://github.com/kilicerdal/release-intelligence/releases/tag/v15.0.0) · [How PR #9 shipped](RELEASE_REVIEW.md) · [Consumer example](../examples/consumer/README.md) · [Browser repeatability](REPEATABILITY.md)

[Interview PDF](../app/portfolio/Portfolio.pdf) · [Release comparison](RELEASE_COMPARISON.md) · [Release Intelligence](../README.md) · [Start here](START_HERE.md) · [Offline exercise](PORTABLE124.md) · [Verification results](../evaluation/v16.0/verification.json) · [Release checklist](V160.md)

[Engineering portfolio](PORTFOLIO15.md) · [WebKit payment case](FOCUS15.md) · [Launch](LAUNCH15.md) · [Reproduction](DELIVERY15.md) · [Final review](REVIEW15.md) · [Self-review and CI](WORKFLOWS15.md) · [AI experiments](AI153.md) · [Download guide](RELEASE15.md)

| What brings you here? | Start here | One question to take away |
| --- | --- | --- |
| **Try the challenge · 5 minutes** | [Take the challenge](https://kilicerdal.github.io/release-intelligence/#case-review) or [open it offline](PORTABLE124.md#make-five-decisions). | What would change your recommendation? |
| **First visit · 30 seconds** | [Watch the introduction](../showcase/Release-Intelligence-v13-intro.mp4) or [read the transcript](../showcase/Release-Intelligence-v13-intro.md). | Which inputs can a passing build miss? |
| **Recruiter · 2 minutes** | [Watch the film](../showcase/Release-Intelligence-v15.0.0.mp4) or [read the transcript](../showcase/Release-Intelligence-v15.0.0.md). | What customer harm did the passing tests miss? |
| **Engineer · 10 minutes** | [Run locally](../README.md#try-it-locally), [reverse the two transactions](DB124.md) and [check a receipt](RECEIPTS124.md). | Why did the balance go negative even though PostgreSQL blocked the second writer? |
| **Technical interviewer · 5 minutes** | [Follow the five-minute walkthrough](INTERVIEW129.md), then [compare AI with rules](AI144.md). | What happens when a program and its test share the same mistake? |

### Current engineering review

[Report integrity](INTEGRITY144.md) · [Workshop](WORKSHOP144.md) · [Parcel pricing](JAVA14.md) · [Refund races](RACE14.md) · [Confidence study](AI144.md) · [v15 acceptance checks](V150.md)

[Java investigation](REGRESSION129.md) · [Interview demonstration](INTERVIEW129.md) · [Design decisions](ENGINEERING129.md) · [Draft recovery](UX129.md) · [Evidence comparison](EVIDENCE129.md) · [Previous release](V144.md)

## Reproduce a result

Use the [verification guide](VERIFY.md) for prerequisites, the [CLI reference](COMMANDS.md) for individual checks and the [evidence catalog](../evaluation/README.md) for original inputs. [Architecture](ARCHITECTURE.md) covers the wider system. [Operations](OPERATIONS.md) covers startup, storage, ports and recovery.

<details>
<summary>Earlier studies and release guides</summary>

[**v12 review and acceptance checks**](V12.md) · [Engineering case study](CASE12.md) · [Shared mistakes in AI review](AI12.md) · [88-second film](../showcase/Release-Intelligence-v12.mp4)

[v11 guided case and 20 changes](V11.md) · [Independent recalculation](AI11.md) · [Public verification summaries](VERIFICATION11.md) · [Earlier findings](FINDINGS.md)

[v10 technical report and acceptance records](V10.md) · [Review a local project](PROJECT10.md) · [Verify the candidate](VERIFY.md)

[Git history and rollout order](HISTORY10.md) · [Concurrent writes and service recovery](SYSTEMS10.md) · [Test quality](SUITES10.md) · [AI experiments](AI10.md)

[v8.4 checklist](V84.md) · [Five-minute guide](FIVE_MINUTES.md) · [White paper](ARCHITECTURE.md) · [Java example](../examples/library/README.md)

[Refund contract](ORACLE.md) · [Incident handoffs](INCIDENT84.md) · [Held-out evaluation](BLIND84.md) · [Detached recordings](MEDIA.md)

[Earlier v8.0 review](V8.md) · [Verification](V8_VERIFICATION.md) · [Case study](DECISIONS_V8.md) · [What failed](FIELD_NOTES.md) · [CLI](COMMANDS.md)

[Forensics](FORENSICS.md) · [Interoperability](INTEROP.md) · [AI and human review](ADVICE.md) · [Review resolutions](TECHNICAL_REVIEW.md)

[v7 review guide](V7.md) · [Verification](V7_VERIFICATION.md) · [Ledger lab](LEDGER.md) · [Intake and approvals](INTAKE.md) · [Model and suite research](RESEARCH.md) · [Human study](REVIEWER_STUDY.md)

[Start here](../README.md) · [Five-minute interview](INTERVIEW.md) · [Earlier case study](CASE_STUDY.md) · [v5.1 verification](V51_VERIFICATION.md)

</details>

## Explore by question

| Question | Evidence and implementation |
| --- | --- |
| Would the payment settle once? | [Inspect the evidence](EVIDENCE.md) · [Compare the code](../assurance/replay.py) · [Challenge the simulation](../tests/test_studio.py) |
| What makes an archive trustworthy? | [CI handoff](../scripts/ci_evidence.py) · [Importer](../github_import.py) · [Workflow rehearsal](GITHUB_DEMO.md) |
| Can a green workflow leave a question open? | [Public PR #41](PUBLIC_REVIEW.md) · [Read-only snapshot](../evaluation/public/pr41.json) |
| How did the checker generalize? | [Known cases](INDEPENDENT.md) · [New Dispatch cases](CONTRACT_STUDY.md) |
| Will a model ignore stale evidence? | [Paired advice trial](ADVERSARIAL.md) · [Earlier test-selection trial](TRIALS.md) |
| How do I reproduce or publish the work? | [Run tests](VERIFY.md) · [Publication audit](PUBLICATION.md) · [Launch plan](LAUNCH.md) |

## Components

Read the [decision records](decisions/README.md) for trade-offs, rejected alternatives and conditions for revisiting them.

| Area | Where to start |
| --- | --- |
| Interactive review | [Tour](STUDIO.md) · [Portable build](../scripts/studio.cjs) · [Architecture](../showcase/architecture-v4.2.png) |
| Reliability | [Reservations and fault drills](ENGINEERING.md) · [Timing samples](../evaluation/engineering/report.json) |
| Evidence integrity | [Collection, assessment policy and historical snapshots](EVIDENCE.md) |
| Human review | [Review queue](../showcase/reviews-v4.1.png) · [Roles and recovery](OPERATIONS.md) |
| Java and REST Assured | [Payment tests](../examples/java/src/test/java/ri/SettlementTest.java) · [Evidence importer](../assurance/junit.py) |
| AI evaluation | [Evaluation arena](ARENA.md) · [Evidence lab](V4.md) · [Protocol and limitations](STUDY_V41.md) |
| CI integration | [Public snapshot](PUBLIC_REVIEW.md) · [Archive rehearsal](GITHUB_DEMO.md) · [Launch guide](LAUNCH.md) |
| Independent exercise | [Two-reviewer challenge](../examples/challenge/README.md) |

## Previous work

See the [archive](ARCHIVE.md) for older reports, experiments and roadmaps. The [media index](../showcase/README.md) distinguishes current demonstration material from historical captures. Files stay at their original paths so older verification reports remain reproducible.
