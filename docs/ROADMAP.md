# Ten-phase delivery map

Historical document · [Current review candidate](../README.md) · [Original phases 11–20](V2.md) · [v2 evidence](V2_VERIFICATION.md)

The local implementation covers all ten phases. External validation is tracked separately below.

| Phase | What to inspect | Verification boundary |
| --- | --- | --- |
| 1 · Foundation | [Northstar](../bank/api.py), account portal and settlement sandbox | Three Chromium journeys and six candidate API tests |
| 2 · Evidence | [Collector](../collect.py), [checksummed artifacts](../artifacts.py), [GitHub reader](../github_import.py) | Real local files and simulated GitHub responses. No hosted PR or workflow verified |
| 3 · Impact map | [Observations](../observations.py), [interactive map](../app/impact.tsx) | Four impacted requirements, six total. Line hits measured in the Python settlement function only |
| 4 · Investigation | [Diagnostic](../tests/probe_timeout.py) and [failure signatures](../intelligence.py) | A real seeded failure plus synthetic product, environment, test and unknown cases. Likely causes remain hypotheses |
| 5 · Risk | [Decision policy](../intelligence.py) | Current, stale, damaged, missing, partially mapped and failing evidence. Review priority is ordinal |
| 6 · AI | [LangGraph analysis](../analyst.py), [local adapter](../local_model.py) | Two installed models, typed selections, source and scenario checks. Advice is constrained to a reviewed catalog |
| 7 · Human decision | [API](../server.py), [database](../schema.sql) | Named reviewers, holds, overrides, rationale, follow-up, version checks and an append-only API history. No deploy permission |
| 8 · Demonstration | [Production launcher](../scripts/start.sh), [Recording · archive](MEDIA.md#release-intelligence) and [architecture](../README.md) | Tested local production build. No AWS or public site. Container recipe awaits a Docker host |
| 9 · Validation | [Fixtures](../benchmark.py), [executable follow-up](../holdout.py), [published results](EVALUATION.md) | Predictions persisted before scoring. Human-blind peer review, real PRs and reviewer time studies remain open |
| 10 · Adoption | [Parcel configuration](../examples/parcel/project.json), [access](../access.py), [recovery](../recover.py) | A second synthetic project, permissions, retention preview, transaction rollback, duplicate delivery and a disposable restore. No external team has evaluated it |

## What the map means

A reviewed requirement lists the checks expected to prove it. The collector matches exact test identities and records normalized requests. For Northstar settlement, the path must also fit the scenario. A second successful call on an already confirmed payment does not count as a timeout retry. Only a 504 with timeout simulation followed by a successful request on the same numbered payment qualifies. Each test has its own resource numbering. No balance is inferred from a line hit.

A **direct** result requires all listed checks to pass with compatible observations. **Indirect** results called the same endpoint without proving the behavior. **Partial** means a required direct check is missing despite at least one qualifying pass. **Failed** exposes a mapped negative result. **Missing** means no corresponding evidence. **Unverified** prevents a current coverage claim when the run is unusable. Non-impacted journeys remain inspectable without altering the settlement denominator.

The standard candidate and diagnostic are separate snapshots. The diagnostic adds exactly one reviewed test link at collection time. The candidate requirements file is preserved. The diagnostic's assessment records the additional link. It is read-only and cannot replace the latest candidate.

## Known limits

- Requirement links and assertion intent are reviewed manually. Shared routes can give indirect evidence even for incidental setup traffic.
- Northstar's one-file diff uses a local before image. Portal browser responses and API calls supply line observations only under explicit test instrumentation.
- Parcel trusts the submitted JUnit route property and its reviewed test mapping. It has no line tracer or model advice.
- A decision explains one snapshot. A new candidate needs a new review. A hold is not an external deployment block.
- The UI uses a narrow synthetic scenario. General repository discovery, arbitrary patch interpretation and production identity management are out of scope for this build.
