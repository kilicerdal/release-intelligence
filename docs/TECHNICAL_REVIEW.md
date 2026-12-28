# Technical review of the local rollout and CLI

An automated coding agent reviewed the rollout implementation separately from its author during the v8.0 development cycle. This is an internal engineering review. Independent human review remains pending.

## Method and scope

The reviewer read the [rollout engine](../assurance/rollout/__init__.py), [test generator](../assurance/rollout/selection.py), [CLI](../assurance/rollout/cli.py), [launcher](../ri) and [package adapter](../assurance/rollout/packages.py). The probes below ran locally against an in-progress build. They used synthetic orders, a temporary in-memory replacement for the payment service and a small synthetic JUnit inventory. No production data or external account was involved.

P1 denotes a possible incorrect approval. P2 denotes missing diagnostic evidence, weak input checks or a recovery failure. The observations below describe the reviewed code at discovery. Use the resolution record for the current status.

## Findings at discovery

### R1 · P1 · A successful response could hide a missing posting

In the second challenge, the customer is due two credits of 6,000 and 4,000 cents. In a test process, replace the order handler with one that returns two 200 responses and zero postings. Run `blind_cases()[1]` and the generated regression for the second case.

Both accepted the empty journal. Checking the cap alone permitted any underpayment. The independent expectation should include each approved posting, in order. Removing, resizing or reordering the credits should fail the generated test and the challenge. The exact split should pass.

### R2 · P1 · A reader could change the next review

Call `report()` and clear the incident list under `candidate` on that returned object. Read the same report again in the same Python process. The incident list stayed empty because the public function exposed a shared mutable cache. In the CLI decision path an empty list meant clearance.

A second read should still contain all ten incidents, beginning with order 240, even if a prior caller edits nested objects in its own result.

### R3 · P2 · An editor could show no findings for a blocked packet

Map one changed file to a passing test called `A::main`. Include another test, `B::other`, with a failure in the same JUnit report. The second test has no active mapping. Pass the packet to `impact`.

The decision blocked correctly, but the findings list was empty. A reviewer should see the unresolved test identity and understand why it blocks the packet. The message should distinguish an unassigned failure from a known source location.

### R4 · P2 · Recovery accepted ambiguous identities

Calling `reconcile({1: 1000}, [("", True, 1000)])` returned no residual. A missing reference also worked with `[(None, 1, 1000)]`. Python treats a boolean as equal to an integer in a dictionary lookup.

Require a nonempty reference and an explicit order identifier of the intended type. Reject malformed account amounts and preserve duplicate-reference and foreign-order checks.

### R5 · P2 · A partial correction could prevent recovery

Call `recover({1: 1000}, [("restore-1", 1, 400)])`. The outstanding 600 cents needed a new posting. The generated reference reused the existing reference and the journal failed validation. A single-use iterator over the original journal was also consumed during the initial reconciliation.

Retain the first posting, allocate a distinct repeatable reference for the remainder and verify the completed journal. A second run should add zero entries.

## Resolution record

The reviewing agent implemented the corrections after reporting the findings. The [regression suite](../tests/test_rollout_review.py) passed all 25 cases locally. The original challenge verdicts, simulated incident count and recovery totals remained unchanged. The [recorded rollout](../evaluation/v8.0/rollout.json) now includes both observed and expected postings.

| Finding | Resolution | Regression check |
| --- | --- | --- |
| R1 | Each generated test uses the original fixed expectations. The challenge and generated test check the status sequence, exact ordered integer credits and cap. | Six incorrect journals fail both checks. The exact split passes. |
| R2 | The public reader returns an independent copy of the internal cached snapshot. | Changing one report's incident list and nested challenge data leaves a new read intact. |
| R3 | Unassigned non-passing checks appear as a packet-level finding with their test IDs. The editor receives no invented path or line. | Failures, errors and skips all surface. Replacing each with success removes the finding. |
| R4 | Recovery requires a printable, nonempty reference, a positive integer order identifier and a positive integer posting. Account residuals must be nonnegative integers. | Blank references, boolean aliases, duplicate references, bad amounts and unknown orders are rejected. |
| R5 | Recovery materializes the journal once and selects a free reference for each remaining correction. | A partially corrected journal with two conflicting references completes in one posting. A second pass makes no change. |

The individual-request probe now also tests both requests in isolation. A regression that affects only the second request is detected. The local replay of the two external package suites matched the frozen inventories of 110 referencing cases and three certifi cases.

Run the review checks from the prepared project root.

```sh
.venv/bin/python -m pytest -q tests/test_rollout_review.py
.venv/bin/python -m assurance.rollout verify
```

Independent human review and validation outside the controlled scenarios remain open.
