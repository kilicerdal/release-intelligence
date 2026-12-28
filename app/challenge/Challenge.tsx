import { useLayoutEffect, useRef } from "react";
import {
  ArrowRight,
  ArrowDownToLine,
  Check,
  RotateCcw,
  Printer,
  GitBranch,
  Database,
  Braces,
  FileCheck2,
  Scale,
} from "lucide-react";
import { case14, dollars } from "./evidence14";
import { useReviewDraft } from "./review-draft";
import {
  bill as charge,
  observations,
  repository,
  sequence,
  traceFor,
} from "./record15";
import { Attribution } from "./Attribution";

const { weak, runs, strength, proof } = case14;
const balance = sequence.final.remaining;
const items = [
  {
    name: "Green build",
    ref: "REBATE-7 · Git " + runs[1].revision.slice(0, 8),
    icon: GitBranch,
    title: "Would you ship this build?",
    prompt:
      "A $1.05 sale earns 10% back. Half a cent must round up. The change rounds ties to the nearest even cent.",
    context: "Maven · " + runs[1].passed + " passed · 0 failed",
    choices: ["Ship the change", "Hold for a tie case"],
    answer: 1,
    why:
      "Passing checks at $1.04 and $1.06 missed $1.05. At 10.5¢ the change paid " +
      proof.actual +
      "¢. The requirement is " +
      proof.expected +
      "¢.",
    action:
      "Hold the release. The CLI reports BLOCK because the required tie test is missing. Add it and check all three revisions.",
  },
  {
    name: "Assertion",
    ref: "REBATE-7 · JUnit 5",
    icon: Braces,
    title: "The new test ran. What did it check?",
    prompt:
      "The new test has the right name. The report is green. Which edit makes it fail on the defect while accepting the original and repair?",
    context: weak.passed + " passed · printed " + weak.actual + "¢",
    choices: [
      "assertEquals(11, actual)",
      "assertEquals(Rebate.cents(105), actual)",
      "assertTrue(actual > 0)",
    ],
    answer: 0,
    why: "The method only printed the value. An independent 11¢ expectation exposes the error. Recomputing it through the changed code would preserve the same mistake.",
    action:
      "Compare the reference, change and repair with the same independent assertion.",
  },
  {
    name: "Concurrency",
    ref: "PAYMENT-482 · PostgreSQL",
    icon: Database,
    title: "Can a waiting writer still overpay?",
    prompt:
      "A wallet requests $60 and a portal requests $50 against a $100 payment. Replay the recorded interleaving. Both requests checked affordability before either posted.",
    context: "Two sessions · Same order",
    choices: [
      "$40 remains. The lock rejects the portal.",
      "$0 remains. The portal refunds only $40.",
      "The balance reaches −$10.",
    ],
    answer: 2,
    why:
      "The portal waited, then subtracted its full $50 using an earlier approval. The database recorded " +
      (balance < 0 ? "−" : "") +
      dollars(Math.abs(balance)) +
      ". A guarded write rechecks the available amount.",
    action:
      "Recheck the limit at the point of the write. Exercise both first writers.",
  },
  {
    name: "AI review",
    ref: "B74709 · Qwen 3.5 27B",
    icon: Scale,
    title: "Would you accept the model’s test?",
    prompt:
      "The first 50 units cost 7¢ each, the next 50 cost 11¢ each, then 17¢ each. The model proposed 150 units with an expected bill of $16.30. Which assertion protects the rule?",
    context: "Recorded model suggestion",
    choices: ["Expect $16.30", "Expect $17.50", "Expect $17.46"],
    answer: 1,
    why:
      "50 × (7 + 11 + 17) = 1,750¢. The reference returns " +
      dollars(charge.control) +
      ", the defect returns " +
      dollars(charge.fault) +
      ". The suggested $16.30 fails on both.",
    action:
      "Keep the distinguishing input and replace the model’s expected amount.",
  },
  {
    name: "Decision",
    ref: "Final decision · Three independent examples",
    icon: FileCheck2,
    title: "What would you tell the release owner?",
    prompt:
      "Imagine these changes are in one release. The rebate is repaired, the AI test is corrected, and the refund fix has only run in a simulator. The original concurrent overpayment was reproduced in PostgreSQL.",
    context: "Practice scenario · No deployment",
    choices: [
      "Release with a dashboard alert",
      "Hold until the repair passes concurrent database checks",
      "Release because the other two fixes passed",
    ],
    answer: 1,
    why: "The remaining risk is a financial write under contention. Passing examples elsewhere cannot establish that the guarded update handles both orders, rollback and retries.",
    action:
      "Verify the guarded update under real contention, including a valid split and an over-limit pair.",
  },
];
const transactionEvents = [
  "Both sessions read $100.",
  "Wallet subtracts $60 and holds the lock.",
  "Portal requests $50 and waits.",
  "Wallet commits. The portal resumes.",
];

function Exhibit({ index, progress }: { index: number; progress: number }) {
  if (index === 0)
    return (
      <>
        <div className="rv-stamp">Rebate.java · Changed</div>
        <pre>
          {runs[1].statement
            .replace(".setScale", "\n  .setScale")
            .replace(".intValueExact", "\n  .intValueExact")}
        </pre>
        <div className="rv-costs">
          {["$1.04", "$1.05", "$1.06"].map((value, i) => (
            <div key={value}>
              <b>{value}</b>
              {i === 1 ? "Untested" : "Passed"}
            </div>
          ))}
        </div>
      </>
    );
  if (index === 1)
    return (
      <>
        <div className="rv-stamp">RebateTest.java</div>
        <pre>{strength.weak.method.replace(/^ {4}/gm, "").trim()}</pre>
      </>
    );
  if (index === 2)
    return (
      <ol className="rv-steps">
        {transactionEvents.map((label, i) => (
          <li key={label} data-lit={i <= progress}>
            <span aria-hidden="true">{i + 1}</span>
            {i <= progress ? label : "Awaiting next step"}
          </li>
        ))}
      </ol>
    );
  if (index === 3)
    return (
      <>
        <div className="rv-stamp">Suggested regression test</div>
        <pre>{"units = 150\nexpectedCents = 1630"}</pre>
        <p>
          The value is an expectation supplied by the model. Check it against
          the tariff.
        </p>
      </>
    );
  return (
    <div className="rv-ledger">
      {[
        ["Rebate repair", "Verified"],
        ["Billing assertion", "Corrected"],
        ["Concurrent refund fix", "Simulation only"],
      ].map(([label, value]) => (
        <div key={label}>
          <b>{label}</b>
          <span>{value}</span>
        </div>
      ))}
    </div>
  );
}
function download(report: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "release-intelligence-practice.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
}
function TraceLink({ index }: { index: number }) {
  const record = observations[index];
  return (
    <a className="rv-trace-link" href={"#" + record.id}>
      {record.label} <ArrowRight aria-hidden="true" />
    </a>
  );
}

export function Challenge() {
  const { draft, available, update, reset } = useReviewDraft(items);
  const { answers, first, review, retry, step, note } = draft;
  const discard = useRef<HTMLDialogElement>(null);
  const index = review ?? answers.length;
  const active = items[index];
  const chosen = !retry && answers[index] !== undefined;
  const heading = useRef<HTMLHeadingElement>(null),
    result = useRef<HTMLHeadingElement>(null);
  const question = useRef<HTMLHeadingElement>(null);
  useLayoutEffect(() => {
    if (step === 3) question.current?.focus();
  }, [step]);
  const key = index + "-" + chosen + "-" + retry;
  const transaction = `Recorded event ${step + 1} of ${transactionEvents.length}. ${transactionEvents[step]}`;
  const previous = useRef(key);
  useLayoutEffect(() => {
    if (previous.current !== key) (chosen ? result : heading).current?.focus();
    previous.current = key;
  }, [chosen, key]);
  const points = (ids: number[]) =>
    ids.filter((v, i) => items[i].answer === v).length;
  const rows = answers.map((value, i) => ({
    chapter: items[i].name,
    reference: items[i].ref,
    original: items[i].choices[first[i]],
    final: items[i].choices[value],
    assessment:
      first[i] === items[i].answer
        ? value === first[i]
          ? "Caught"
          : "Reconsider"
        : value === items[i].answer
          ? "Corrected"
          : "Missed",
    explanation: items[i].why,
    next: items[i].action,
    evidence: traceFor(i),
  }));
  function choose(value: number) {
    const updated = answers.slice();
    updated[index] = value;
    update({
      answers: updated,
      first: first.length === index ? [...first, value] : first,
      review: index,
      retry: false,
    });
  }
  const controls = (
    <div className="rv-actions rv-draft">
      <p className="rv-muted">
        {available
          ? "Saved in this tab. You can leave the workshop and return."
          : "Tab storage is unavailable. You can switch exercises here, but reloading or leaving this file or site can clear your review."}
      </p>
      <button
        className="rv-subtle"
        onClick={(event) => {
          // WebKit pointer activation may leave focus on the previous control.
          event.currentTarget.focus();
          discard.current?.showModal();
        }}
      >
        <RotateCcw aria-hidden="true" />
        {active ? "Reset challenge" : "Start a new review"}
      </button>
      <dialog
        ref={discard}
        aria-labelledby="rv-discard-title"
        aria-describedby="rv-discard-help"
      >
        <h3 id="rv-discard-title">Clear this review?</h3>
        <p id="rv-discard-help">
          This removes your answers, corrections and note from this tab.
          {!active && " Save your report first if you want a copy."}
        </p>
        <div className="rv-actions">
          <button
            aria-describedby="rv-discard-help"
            onClick={() => discard.current?.close()}
          >
            Keep my review
          </button>
          <button
            className="rv-clear"
            onClick={() => {
              discard.current?.close();
              reset();
            }}
          >
            Clear answers and restart
          </button>
        </div>
      </dialog>
    </div>
  );
  if (!active)
    return (
      <section className="rv-finish">
        <div className="rv-ink">
          <small>Release Intelligence · Personal engineering report</small>
          <Attribution />
          <h2 ref={heading} tabIndex={-1}>
            {points(answers)} of 5 decisions supported
          </h2>
          <p>
            You caught {points(first)} on the first attempt and corrected{" "}
            {rows.filter((x) => x.assessment === "Corrected").length} after
            reviewing the evidence. This practice score has no effect on release
            approval. All cases are synthetic.
          </p>
          {note && <p className="rv-quote">“{note}”</p>}
          <div className="rv-actions">
            <button className="rv-primary" onClick={() => window.print()}>
              <Printer aria-hidden="true" />
              Print or save as PDF
            </button>
            <button
              onClick={() =>
                download({
                  format: "ri-practice-1",
                  tool: {
                    name: "Release Intelligence",
                    author: "Erdal Kilic",
                    repository,
                  },
                  scope: "Synthetic practice only",
                  first: points(first),
                  current: points(answers),
                  note,
                  rows,
                })
              }
            >
              <ArrowDownToLine />
              Save my report
            </button>
          </div>
          <p className="rv-export">
            Print a formatted copy or use Save my report to download JSON. Both
            include your first answers, corrections and note.
          </p>
        </div>
        {rows.map((row, i) => (
          <section className="rv-sheet" key={row.chapter}>
            <div className="rv-bar">
              <small>
                {row.assessment} · {row.reference}
                <span className="rv-paper-id">{row.evidence.offline}</span>
              </small>
              <button
                onClick={() => {
                  update({ step: 0, retry: true, review: i });
                }}
              >
                Retry {row.chapter}
              </button>
            </div>
            <h3>
              {row.chapter} · {row.final}
            </h3>
            {row.original !== row.final && <p>First call · {row.original}</p>}
            <p>{row.explanation}</p>
            <b>{row.next}</b>
            <TraceLink index={i} />
          </section>
        ))}
        {controls}
      </section>
    );
  const Icon = active.icon;
  return (
    <>
      <Attribution />
      <div className="rv-path" role="group" aria-label="Five review chapters">
        {items.map(({ name }, i) => (
          <span
            key={name}
            aria-current={index === i ? "step" : undefined}
            data-done={!!(answers[i] !== undefined)}
          >
            {i + 1} · {name}
          </span>
        ))}
      </div>
      <div className="rv-columns rv-chapter" data-chapter={index}>
        <section className="rv-ink">
          <small>
            <Icon />
            {active.ref}
          </small>
          <h2
            ref={heading}
            tabIndex={-1}
            aria-describedby={
              index === 2 && !chosen && step === 0
                ? "review-progress"
                : undefined
            }
          >
            {active.title}
          </h2>
          <p>{active.prompt}</p>
          <Exhibit index={index} progress={step} />
          <div className="rv-context">{active.context}</div>
        </section>
        <div className="rv-sheet">
          {!chosen ? (
            <>
              <small>Chapter {index + 1} / 5 · Your call</small>
              <h3
                tabIndex={-1}
                ref={question}
                aria-describedby={
                  index === 2 && step === 3 ? "review-final-event" : undefined
                }
              >
                {index === 2 && step < 3
                  ? "Advance the two sessions"
                  : index === 4
                    ? "Defend your decision"
                    : "Choose the strongest answer"}
              </h3>
              {index === 2 && step < 3 ? (
                <>
                  <p id="review-progress" role="status" aria-atomic="true">
                    {transaction}
                  </p>
                  <button
                    className="rv-primary"
                    onClick={() => update({ step: step + 1 })}
                  >
                    Advance transaction <ArrowRight />
                  </button>
                </>
              ) : (
                <>
                  {index === 2 && <p id="review-final-event">{transaction}</p>}
                  {index === 4 && (
                    <label>
                      Reason for the release owner (optional)
                      <textarea
                        placeholder="Which customer impact matters most?"
                        maxLength={400}
                        rows={3}
                        value={note}
                        onChange={(e) => update({ note: e.target.value })}
                      />
                      <span className="rv-muted">
                        Use synthetic details only. The note stays in this tab
                        and appears in the report.
                      </span>
                    </label>
                  )}
                  {active.choices.map((choice, i) => (
                    <button
                      key={choice}
                      className="rv-option"
                      onClick={() => choose(i)}
                    >
                      <span aria-hidden="true">
                        {String.fromCharCode(65 + i)}
                      </span>
                      {choice}
                    </button>
                  ))}
                </>
              )}
              <p className="rv-muted">
                First answers stay in the report. You can revisit any chapter
                after the review.
              </p>
            </>
          ) : (
            <>
              <small>
                {answers[index] === active.answer ? (
                  <>
                    <Check />
                    Supported by evidence
                  </>
                ) : (
                  "Worth reconsidering"
                )}
              </small>
              <h3 tabIndex={-1} ref={result}>
                {active.choices[active.answer]}
              </h3>
              <p>Your call · {active.choices[answers[index]]}</p>
              <p>{active.why}</p>
              <p className="rv-note">{active.action}</p>
              <button
                className="rv-primary"
                onClick={() => {
                  update({ review: null, step: 0 });
                }}
              >
                {answers.length === items.length
                  ? "View my report"
                  : "Next chapter"}{" "}
                <ArrowRight />
              </button>
              <TraceLink index={index} />
            </>
          )}
        </div>
      </div>
      {answers.length > 0 && controls}
    </>
  );
}
