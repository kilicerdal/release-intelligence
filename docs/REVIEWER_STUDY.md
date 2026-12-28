# Does the summary improve a release decision?

**Protocol review-1 · awaiting participants.** The experiment and scoring software are ready for a supervised local session. No one has been enrolled. The [browser challenge](http://127.0.0.1:3000/showcase#practice), automated tests, earlier pilot and AI responses contribute zero observations to this study.

## Question and design

Can a reviewer identify the appropriate release status more often with Release Intelligence than with the underlying evidence alone? The primary outcome is the within-reviewer difference in the fraction of correct decisions. Secondary outcomes are the median time per decision, approvals of defective builds and approvals of any build with inadequate evidence.

The [task bank](../assurance/reviewer_study.py) specifies ten synthetic releases and independent answer keys before scoring. The verifier replays the actual providers against the complete test matrix, even for cases where a report hides a known product defect. A correct implementation with one omitted assertion is an evidence gap. Approving that case counts as a false approval. Approving the partial repair with omitted high-value payments also counts as a missed defect.

Each reviewer sees five raw packets and five with the policy summary. The two views contain identical underlying evidence for a given case. Only the assisted view adds a recommendation and supporting actions. Every reviewer sees one member of each matched pair in each arm. The order interleaves the conditions. Across a complete block of four assignments each task appears early and late in each arm. Two complete controls present different row orders. Repeated exposure, learning and memory may affect performance.

## Operator procedure

1. Use volunteers who understand automated checks and have not seen the answer key or practiced these scenarios. Do not collect names, employer details or live release data. Explain the stored fields, voluntary participation and how to withdraw.
2. Before showing any cases, prepare a block of four numbered slips, starting at 0. Shuffle and draw without replacement. Use the next four consecutive numbers for another block. Record incomplete sessions separately as counts. Never select an assignment based on outcomes.
3. Run the first command below with the assigned number. Use a quiet terminal. Allow the reviewer to read the consent prompt privately. Declining creates no record. After consent, the first valid answer advances the session. Q discards the entire unfinished session. The clock measures the interval from the printed packet to submission, including corrections to invalid input. Stop and record an interruption rather than treating an interrupted time as representative.
4. Keep the answer key, scored feedback and the showcase out of view through the last answer. Do not coach the participant. The summary itself can reveal the intended decision. The experiment measures the use of assistance, including simple agreement with that advice.
5. The operator can remove a submitted record at the participant's request using the random withdrawal code printed after completion. Store all individual records locally, outside the repository. Delete those records after the agreed review period. Share only aggregate results with permission.

```sh
.venv/bin/python -m assurance.reviewer_study run 0
.venv/bin/python -m assurance.reviewer_study analyze
```

The first command uses exclusive creation for each slot under `.local/reviewer-study`. A local file owner can still edit the output. Use a supervised session on a trusted machine. A clock value outside zero to one hour per answer, duplicate participant or assignment, incomplete record, invalid answer, wrong arm or out-of-order case invalidates the analysis. Timing must be strictly positive.

## Read the results

- **Accuracy** uses all submitted decisions in the arm. The paired change is the mean of each participant's assisted accuracy minus their raw accuracy.
- **Missed defects** counts approvals with a provider failure in the complete matrix. Use the defective release count as its denominator.
- **False approvals** counts every Ready answer where the case key requires review or declares evidence insufficient. Missed defects are a subset. Do not add the two counts.
- **Investigation time** uses the pooled median seconds per arm. Faster answers may be less accurate. Report both alongside participant count, completion and withdrawals.

Analyze only after closing each block. Keep incomplete blocks visible in the limitations. Treat results as descriptive. A small supervised synthetic comparison with correct suggestions cannot measure production effectiveness, automation bias under misleading advice or independent model quality.

```sh
.venv/bin/python -m assurance.reviewer_study verify
.venv/bin/python -m pytest -q tests/test_showcase.py
```

These commands test provider outcomes, assignment balance, privacy controls, first-response handling and the scorer. They do not create participant records.
