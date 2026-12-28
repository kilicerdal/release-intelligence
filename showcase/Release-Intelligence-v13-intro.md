# Release Intelligence · Would you ship it?

[Watch the introduction](Release-Intelligence-v13-intro.mp4) · 00:30 · Silent · Synthetic cases · [Java evidence](../docs/REGRESSION129.md)

## 00:00 · Would you ship it?

Both tests passed for the changed Java code. A book could be returned before the due date, and a later return was overdue.

## 00:05 · Who tested the due date?

The existing tests cover February 28 and March 1. The requirement map calls for a third check on February 29 itself.

## 00:10 · On time. Marked late.

On the same Git revision, the generated test expected overdue to be false. The application returned true. The same defect appeared on ordinary due dates.

## 00:15 · One test. Three builds.

The expanded suite passed on the original implementation, failed on the change and passed after the repair. All three ran the same test source.

## 00:20 · A rebate lost one cent.

Another green build returned 10 cents. The contract requires an 11-cent rebate. An independent test caught the shortfall and passed on the repair.

## 00:25 · Hold both changes.

Hold both defective candidates. The mapped checks pass on both repairs. A reviewer still needs to confirm the source of the evidence before deciding whether to release.
