# Release Intelligence · The next 20 phases

[Current implementation and acceptance results](../V4.md)

**Original planning proposal · v2.0.0-rc.1 to v4.0 · No new service fees required for the core path**

[Interactive roadmap and local trial](index.html) · [Original verification](../V2_VERIFICATION.md) · [Local trial data](local-trial.json)

**A reviewer should be able to challenge every recommendation by running the test that would prove it wrong.** Show the change, competing claims, a decisive test, the observed outcome and the person responsible for the decision. Preserve every miss.

## Start with the disagreement

The [v2 study](../../evaluation/v2/metrics.json) recorded seven first-test discoveries for the experimental rules, one for Qwen Coder alone and seven for the combination. Of the 16 rejected model outputs, rerunning the saved validator identifies 13 unrelated citations and three unsupported selections. These are different problems from an accepted recommendation that misses a defect.

For this plan I ran two installed local models on four deliberately chosen, previously inspected cases. Both received the same revised prompt in plain-text mode. The original v2 validator checked their answers. I also reran the underlying synthetic scenarios. The results below do not change the original benchmark.

| Known case | Rules | Qwen3.5 27B | Decisive evidence |
| --- | --- | --- | --- |
| 16 · Two changes | Timeout retry | Insufficient funds | An over-balance request incorrectly settled. The larger model found a useful test that the ranker missed. |
| 8 · Repeated timeout | Confirmed replay | Confirmed replay | Both missed it. Two timeouts followed by success left $950 instead of $975, even though the ledger listed one debit. |
| 4 · Missing test | Normal payment | Abstained | Neither offered test could reveal the defect. Request a new exact-balance scenario. |
| 5 · Wrong citation in the original study | Exact balance | Abstained | The original Qwen Coder answer picked the right test but cited a logging line. The exact-balance request returned 409. |

**Technical finding.** The installed Ollama runner returned HTTP 501 for all four schema-constrained 27B requests and reported an unavailable grammar library. A separate plain-text pass worked with strict application validation. In that pass the 27B model had two accepted choices, two abstentions and one discovery. The 3B model wrapped all four replies in Markdown, so the strict JSON validator rejected them. This is a compatibility experiment on known examples. It cannot establish model superiority. No ChatGPT, Claude or Copilot answers were collected.

## Three improvements to pull forward

1. **Test the tests.** Keep the debit counter correct while changing the actual balance. Require the independent balance assertion to catch it. Case 8 already supplies this example.
2. **Control what leaves the laptop.** Preview the exact outbound text. Use only synthetic inputs by default. Omit raw logs, tokens, credentials, identity fields, private decisions, attachments and local paths. Show the destination before any external request.
3. **Make every demo reproducible.** Give visitors a read-only replay with the source revision, prompt, model identifier, validator version, test results and limitations. Include one-click reset for a disposable practice session. Label recordings and manual submissions separately from live runs.

## Provider strategy

Use one comparison format. Record the assistant product, underlying model when disclosed, access method, enabled tools, source revision, prompt fingerprint, output, validation outcome, timing, cost status and test outcome. When a product hides its underlying model, record "unknown". Matching underlying models can produce correlated answers.

| Surface | First use | Optional integration | Spending boundary |
| --- | --- | --- | --- |
| ChatGPT | Give a reviewer a synthetic change to analyze, then import a structured reply. | An explicitly invoked Codex client can produce structured results. Record Codex as a distinct client. The OpenAI API is another integration. | [Codex authentication](https://developers.openai.com/codex/auth/) and [structured output](https://developers.openai.com/codex/noninteractive/) depend on the chosen client. [OpenAI API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) is separate. |
| Claude | Ask for the strongest counterexample and missing assertion. | Add a supported Claude integration after verifying account access and permissions. | Treat the [Claude API](https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan) as separately metered. Plan credits vary. |
| GitHub Copilot | Use a synthetic diff and ask for a regression test in the developer workflow. | Use the [Copilot SDK](https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/authenticate) only with verified access. Separate PR comments from measured model answers. | [Copilot Free](https://docs.github.com/en/copilot/get-started/plans) has limited access. Do not assume unlimited SDK requests. |
| Local Ollama | Run the entire baseline, comparison and fallback offline. | Compare the installed 3B and 27B models with capability detection and [structured output](https://docs.ollama.com/capabilities/structured-outputs) where supported. | No metered model API required. Existing hardware, energy and subscriptions are outside the new-service budget. |

Keep all cloud connectors off by default. Manual copy and paste uses whatever access a reviewer already has and still shares the copied text with that service. Decline automatic calls when price, permission, remaining allowance or overage behavior is unknown. Keep unavailable providers visible. Never fabricate an answer or silently substitute a provider.

## Track A · Compare advice and prove it with tests

### Phase 21 · v2.1 · Shared review packet

**Build** one export for every assistant, with a numbered diff, requirement, available tests, missing evidence and response schema. Keep answers and expected failures in a separate scoring file. Add a preview of omitted sensitive fields.

**Accept** when all reviewers see identical task content, malformed replies and stale revisions fail closed, and offline mode makes no external request. Start by reconciling the four choices in analyst.py with the seven in assurance/selection.py.

### Phase 22 · v2.2 · Local model compatibility

**Build** an Ollama capability check, model digest tracking, cold and warm timings, a bounded timeout, and separate error categories for unavailable runtime, invalid format, weak citation, abstention and wrong choice. Compare both installed models.

**Accept** when the observed 501 and Markdown-fenced reply are reproducible regression cases. A text fallback must pass the same validator. Any optional normalization retains the original response and its transformation history. Rules remain available when the model is offline.

### Phase 23 · v2.3 · ChatGPT and Codex review

**Build** a copyable prompt, structured response import and evidence viewer. Offer a separate read-only Codex workflow for supported installations. Use the same evidence budget in comparative trials.

**Accept** when a reviewer can trace each claim to the correct numbered line and revision. An invented source, altered requirement or missing credential cannot create verified advice. Show manual import, Codex and API modes distinctly.

### Phase 24 · v2.4 · Claude counterexamples

**Build** a second independent review using the same packet. Then run a separate critique task asking which specific scenario could invalidate the proposed repair. Translate the counterexample into amount, event order, expected state and invariants.

**Accept** when a claimed counterexample can be confirmed, contradicted or marked untestable. Keep initial answers sealed before revealing any other opinion. Score critique separately from first-test selection.

### Phase 25 · v2.5 · GitHub Copilot in the developer workflow

**Build** a PR-ready prompt, a developer-facing test suggestion and a mapping back to a reviewed requirement. Import a Copilot reply manually first. Add the supported SDK only after verifying access. Separate GitHub workflow ingestion from Copilot suggestions.

**Accept** when the response is tied to the correct repository, PR and commit. A new commit invalidates stale advice. No automatic posting, merging or code execution. A hosted label requires a real controlled run after GitHub publication is separately authorized.

### Phase 26 · v2.6 · Blind comparison and disagreement

**Build** a split screen with anonymous recommendations, the cited evidence, the cheapest distinguishing test, and its result. Reveal provider names after the reviewer records a preference. Show the rules baseline beside the assistants.

**Accept** when case 16 demonstrates useful disagreement and case 8 demonstrates a shared miss. Two agreeing assistants cannot clear a finding. Deduplicate equivalent suggestions and disclose correlated model identities.

### Phase 27 · v2.7 · Turn suggestions into executable tests

**Build** a restricted scenario description with account state, amount in cents, timeout schedule, retries and explicit assertions. Generate draft pytest, Java REST Assured and Playwright checks from reviewed templates. Run only supported operations in a disposable sandbox.

**Accept** when a new test exposes the seeded failure on the original version, passes on the repaired version and fails again when the defect is deliberately reintroduced. Reject arbitrary commands and unsupported steps. A reviewer controls promotion into the regression suite.

### Phase 28 · v2.8 · Investigate missing evidence

**Build** a bounded investigation that can request a specific artifact, inspect the prior revision or propose one diagnostic. Store the evidence behind every claim. Stop after two evidence requests and one diagnostic in the initial design.

**Accept** when the system abstains on case 4 and requests an exact-balance test. A misleading log, missing attachment or conflicting rerun cannot become a release approval. Reviewers can inspect every read and replay the investigation offline.

### Phase 29 · v2.9 · Evaluate value, cost and reliability

**Build** a versioned benchmark split by change family. Compare rules, each standalone assistant, rules with fallback and selective second opinions under equal limits. Include safe changes with sufficient evidence, genuine gaps, incomplete runs and defects outside the catalog.

**Accept** when predictions are sealed before scoring. Report discoveries over all opportunities, defective cases and detectable defects. Include false alarms, harmful overrides, rejection reasons, median and p95 latency, cost, and paired wins and losses. A missing provider is untested. Require fresh independent evidence before changing defaults.

### Phase 30 · v3.0 · The flagship demonstration

**Build** a three-minute guided case study and an unguided reviewer task. Show the nine green checks, the incomplete repair, a disagreement, an executable counterexample, the corrected run and human sign-off. Include a second example in which all assistants are wrong.

**Accept** when a fresh installation completes the offline path and a reviewer can trace a conclusion to its artifact. Run the prepared independent pilot before claiming time savings. Publish a provider coverage table separating live, manual, recorded and unavailable paths.

## Track B · Prove the system holds up under failure

### Phase 31 · v3.1 · Crash recovery and reconciliation

**Build** a disposable PostgreSQL-backed payment provider and inject a controlled process stop after a committed debit but before acknowledgement. Separate durable payment state from the reviewer database.

**Accept** when a restarted worker reconciles one debit, restores the correct final state and returns the same result on another retry. Preserve the original in-memory fixture for comparison.

### Phase 32 · v3.2 · Event ordering and duplicate delivery

**Build** a local event simulator with a transactional outbox, duplicate messages, delayed confirmations and a replayable event timeline. Start with PostgreSQL and avoid additional infrastructure until needed.

**Accept** when a duplicated, reordered or delayed event cannot create a second posting or reverse a terminal state. Export a minimal failing event sequence and deterministic seed.

### Phase 33 · v3.3 · Cross-version API compatibility

**Build** a consumer/provider matrix pairing an older Java client and the current portal with two API versions. Test changed enums, money units, optional fields and error responses. Use Pact if the services now version independently.

**Accept** when an HTTP 200 response with the wrong monetary unit breaks the appropriate consumer contract. Show exactly which combinations remain safe.

### Phase 34 · v3.4 · Database migration and rollback

**Build** a rehearsal on disposable snapshots with mixed old and new clients, interrupted backfills, a failed migration and recovery. Compare account totals, transaction IDs, audit rows and artifact digests.

**Accept** when an unsafe upgrade is caught before promotion, rerunning a backfill is idempotent and the restore preserves financial invariants. Record recovery time and the last verified recovery point.

### Phase 35 · v3.5 · Property-based and mutation testing

**Build** generated payment sequences with Hypothesis and targeted Java mutations with PIT where the relevant logic exists in Java. Shrink failures to their shortest reproducible example. Track which assertions kill which mutations.

**Accept** when the suite detects a wrong balance even with one debit ID, repeated callbacks and boundary errors. Separate equivalent mutants, surviving valid mutants and invalid runs. Retain a replay seed for every discovered failure.

### Phase 36 · v3.6 · Load, contention and resilience

**Build** bounded local load tests for concurrent settlement, collector bursts, a stalled worker and model unavailability. Compare ordinary traffic and retry storms with the same workload seed.

**Accept** when every result includes throughput, p95/p99 latency, queue delay, error rate, resource limits and invariant violations. A fast run with a duplicate debit fails. Establish thresholds from reproducible baselines.

### Phase 37 · v3.7 · Release policy simulator

**Build** a shadow comparison of two policies on the same immutable evidence. Let reviewers change evidence freshness, required assertions and escalation criteria and inspect every affected decision.

**Accept** when missed defects, unnecessary holds and review workload are shown separately. Simulations cannot change past decisions or deploy a new policy. Include an example where a stricter rule adds work with no additional detection.

### Phase 38 · v3.8 · Read-only assistant access through MCP

**Build** a small set of tools for compatible clients to retrieve an assessment, list evidence gaps and compare revisions. Return minimal structured fields and stable evidence links. Support per-project permissions and an audit log.

**Accept** when every tool enforces the caller's scope, denies cross-project data and exposes no approval, command or deployment operation. Keep an offline export for clients without a verified connector.

### Phase 39 · v3.9 · Verify the release after rollout

**Build** a simulated local rollout with synthetic traffic and traceable business events. Compare predicted risks with observed receipts, balances, unconfirmed payments and latency. Show what the pre-release checks missed.

**Accept** when a seeded post-release anomaly points to the responsible version, a missed test and a proposed rollback or hold. A human initiates any remediation. Label every displayed event as simulated.

### Phase 40 · v4.0 · Independent engineering challenge

**Build** a reproducible challenge pack for a second engineer to introduce a previously unseen defect in an unfamiliar service. Hide labels from the system until predictions are recorded. Compare reviewers with and without assistance.

**Accept** when another engineer can set up the project, introduce and reproduce the change, inspect the evidence and explain a decision without coaching. Publish the protocol and limitations only with permission. Preserve negative results and unresolved disagreements.

## Execution order and investment

| Milestone | Suggested scope | Rough engineering effort |
| --- | --- | ---: |
| First useful release | 21–22 plus one small mutation and crash-recovery example | 6–10 focused days |
| Assistant comparison | 23–26 with manual imports and blind review | 8–14 days |
| Evidence and evaluation | 27–30 including the guided demo | 14–24 days |
| Reliability portfolio | 31–36 with reusable failure fixtures | 24–42 days |
| Policy, access and outcomes | 37–40 | 15–26 days |

These are planning estimates for one engineer. They exclude waiting for reviewers, hosted activation and optional commercial integrations. Re-estimate after the first benchmark. A full roadmap is a menu of investments. The strongest short path is **21 → 22 → 26 → 27 → 31 → 35 → 39**, using manual comparison inputs until individual provider integrations justify themselves.

## First sprint backlog

- Freeze the original 20 examples and create new families for future evaluation. Treat every inspected case as a regression test.
- Add a versioned packet and validator with distinct reasons for missing coverage, incorrect citation, unsupported test, unavailable service and incorrect prediction.
- Replay cases 4, 5, 8 and 16. Show the original choice, supporting evidence and executed result on one screen.
- Let a reviewer add a manual response, preview exact data leaving the project and reset the session. Keep provider access off by default.
- Demonstrate case 8 with one balance assertion disabled. Re-enable it and rerun the scenario. Record the evidence that changes the decision.
- Publish no claims about superiority, business savings or adoption until the corresponding independent measurement exists.
