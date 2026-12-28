[![Release Intelligence. A wallet returns $60 and a portal returns $50 against a $100 payment.](../showcase/signature-v12.9.png)](../README.md)

# Which test should have stopped the merge?

**Engineering case study · Erdal Kilic · Independent project · v12.9**

[Watch the two-minute investigation](../showcase/Release-Intelligence-v12.9.mp4) · [Text version](../showcase/Release-Intelligence-v12.9.md) · [Run the demo](../README.md#try-it-locally)

## The decision in 30 seconds

I would **hold this candidate**. Two passing branches enable refunds against the same payment. Both requests succeed, yet order 240 gets $110 back on $100. I added an assertion across the posted credits and tested a repair that checks the remaining balance at posting time. Then I tried to disprove the fix with a valid split and a one-cent boundary. A release owner still needs to reconcile posted credits and review the repair.

This is a controlled engineering exercise. The [Git merge](HISTORY10.md) and the [concurrent replay](DECISIONS_V8.md) are distinct fixtures. They test the same rule. Neither describes an employer or a production incident.

## How the evidence travels

```mermaid
flowchart LR
    A["Recorded Git merge and rollout"] --> G["Decision walkthrough"]
    B["Repair · Three live Python calculations"] --> C["FastAPI · field/run"]
    C --> D["Browser checks ordered credits and fingerprints"]
    E["Recorded expected credits"] --> D
    D --> G
    H["Two PostgreSQL writers"] --> I["FastAPI · field/refunds"]
    I --> J["Database trials · Waits and committed balances"]
    K["Recorded AI replies"] --> L["Independent arithmetic"]
    L --> M["AI audit · Advisory only"]
    G --> R["Release owner"]
    J --> R
    M --> R
```

The [dashboard](../app/decision/Decision.tsx) starts from recorded evidence. **Repair** runs [deterministic Python calculations](../assurance/field/lab.py) on the local service. The [browser verifier](../app/decision/replay.ts) compares every field with a fixed case and recomputes the fingerprint. A mismatched result invalidates the export, including an earlier successful run. This detects inconsistent receipts. It cannot authenticate the publisher.

**Database trials** runs [a separate two-session PostgreSQL experiment](DB124.md). Both policies wait for the first writer. Only one rechecks the balance when the row becomes available. The original candidate posts $110 in either order. The repair posts $60 with the wallet first and $50 with the portal first. The database trial download contains the two committed attempts for each schedule.

## Why a plausible fix failed

A rule that refuses every second request passes the original example. A customer with two legitimate credits exposes the flaw. Each cell below lists the individual credits that post in order.

| Requests on $100 | Candidate | Reject every second request | Check remaining balance | Required |
| --- | --- | --- | --- | --- |
| $60 then $50 | $60 + $50 | $60 | $60 | $60 |
| $60 then $40 | $60 + $40 | $60 | $60 + $40 | $60 + $40 |
| $60 then $40.01 | $60 + $40.01 | $60 | $60 | $60 |

The middle policy is a simulation. The other results come from the [payment benchmark](../evaluation/v10/benchmark.json). The rule rejects an unaffordable request in full. Testing only the final cap would miss the $40 underpayment.

## What I would challenge in a design review

**Could a high pass rate hide a serious problem?** Yes. Ten of 10,000 orders differed in the synthetic rollout. Every concurrent order failed. I would monitor the concurrent population separately and reconcile $100 already credited. A rollback only addresses future requests.

**What if the test makes the same mistake?** A separate utility study shifted unit 51 into the cheaper tier. The program, test and model all returned $18.31. Rebuilding the tiers produced $18.35. In [48 recorded first replies](AI12.md), recalculation diverted 16 unsafe approvals. It also doubled referrals from 16 to 32. Rules alone made the same 16 approvals. In a [fresh blind study](AI124.md), adding the model referred eight correct charges that arithmetic alone could clear. A mistaken written requirement could still mislead both implementations.

**How would I reproduce it?** Open [the decision](http://127.0.0.1:3000/decision), choose **Compare repairs**, then **Verify live**. Run the three Python controls. Next, open **Database trials**, run all twelve schedules and reverse the first writer. Compare the two exports and rerun [the verification suite](VERIFY.md). These controlled results cannot establish production readiness.

[System architecture](ARCHITECTURE.md) · [Evidence validation](VERIFICATION11.md) · [Current acceptance checks](V134.md)
