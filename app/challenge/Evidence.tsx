import { useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { case14, dollars } from "./evidence14";
import { ProjectLink } from "./Attribution";
import {
  bill,
  observations,
  proposal,
  rawProposal,
  sequence,
} from "./record15";

type RecordId = (typeof observations)[number];
const { runs, strength, proof, rule } = case14;
const [, green, , regression, repair] = runs;
const money = (cents: number) =>
  (cents < 0 ? "−" : "") + dollars(Math.abs(cents));

function Facts({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="rv-facts">
      {rows.map(([key, value]) => (
        <div key={key}>
          <dt>{key}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

const stages = [
  {
    name: "Original tests",
    run: green,
    title: "The required test is missing.",
    reason:
      "Maven ran the two tests it found. Both passed. Release Intelligence also checks the requirement map. Neither test covers the tie at $1.05, so the CLI blocks the release before a failure is even observed.",
  },
  {
    name: "Add the assertion",
    run: regression,
    title: "The required test failed.",
    reason:
      "Only the suite changed. On the same Git revision the new assertion expected " +
      proof.expected +
      "¢ and observed " +
      proof.actual +
      "¢. The reason for blocking is now a demonstrated underpayment.",
  },
  {
    name: "Repair the code",
    run: repair,
    title: "The repair is ready for review.",
    reason:
      "The same expanded suite passes on the repair. The CLI returns exit 3 because a reviewer must still verify who produced the evidence and which build it covers.",
  },
];

function Build() {
  const [step, choose] = useState(0);
  const { name, run, title, reason } = stages[step];
  const gate = run.gateExit === 3 ? "Review" : run.decision;
  return (
    <>
      <p>
        One contract, three builds. Compare what Maven ran with what the release
        requires. <strong>Hold</strong> is the reviewer’s call.
      </p>
      <div
        role="group"
        className="rv-actions rv-switch"
        aria-label="Rebate build"
      >
        {stages.map((s, i) => (
          <button
            aria-pressed={i === step}
            key={s.name}
            onClick={() => choose(i)}
          >
            {i + 1} · {s.name}
          </button>
        ))}
      </div>
      <div className="rv-columns">
        <section className="rv-ink">
          <small>
            {name} · Git {run.revision.slice(0, 8)}
          </small>
          <h2>
            {run.passed} of {run.passed + run.failed} passed
          </h2>
          <p>REBATE-7 · {rule}.</p>
          <Facts
            rows={[
              [
                "$1.04 · Below tie",
                run.tests["rewards.RebateTest::belowHalfCent"],
              ],
              ["$1.05 · Exact tie", run.boundary],
              [
                "$1.06 · Above tie",
                run.tests["rewards.RebateTest::aboveHalfCent"],
              ],
            ]}
          />
          <p>Required JUnit method</p>
          <code>{strength.test}</code>
        </section>
        <section className="rv-sheet">
          <small>
            Release check <code>ri annotate --enforce</code>
          </small>
          <span className="rv-hidden" role="status" aria-atomic="true">
            {name}. {run.passed} of {run.passed + run.failed} tests passed.{" "}
            {gate}, exit {run.gateExit}. {title}
          </span>
          <h2>
            {gate} · exit {run.gateExit}
          </h2>
          <h3>{title}</h3>
          <p>{reason}</p>
          <div className="rv-note">
            Maven exit {run.mavenExit} · CLI {run.decision}
          </div>
          <button
            className="rv-primary"
            onClick={() => choose((step + 1) % stages.length)}
          >
            {stages[step + 1]?.name ?? "Restart comparison"}
            <ArrowRight aria-hidden="true" />
          </button>
        </section>
      </div>
    </>
  );
}

function Assertion() {
  return (
    <>
      <p>
        Two isolated Maven builds used Git {green.revision.slice(0, 8)} and the
        same JUnit identity. The mutation experiment removed only the assertion.
        The print-only result has no CLI verdict.
      </p>
      <div className="rv-columns rv-chapter">
        {[strength.weak, strength.strong].map((test, i) => {
          const changed = test.runs[1];
          return (
            <section
              className={i ? "rv-ink" : "rv-sheet"}
              key={test.classification}
            >
              <small>
                {i ? "Assertion present" : "Print only"} · {test.classification}
              </small>
              <h2>
                {changed.passed} of {changed.passed + changed.failed} passed
              </h2>
              <pre className="rv-method">
                {test.method
                  .replace(/^ {4}/gm, "")
                  .replace(/^ {4}/gm, "  ")
                  .trim()}
              </pre>
              <p>
                Observed {changed.actual}¢.{" "}
                {i
                  ? "The independent 11¢ expectation catches the shortfall."
                  : "JUnit never compared the output against the requirement."}
              </p>
            </section>
          );
        })}
      </div>
      <p>
        The asserted test passes on the original code and the repair. The
        release check separately reports{" "}
        <b>BLOCK · exit {regression.gateExit}</b> on the failing build and{" "}
        <b>Review · exit {repair.gateExit}</b> on the repair.
      </p>
    </>
  );
}

function Refund() {
  return (
    <div className="rv-columns">
      <section className="rv-ink">
        <small>PostgreSQL · Wallet first · Wait and commit</small>
        <h2>{money(sequence.final.remaining)} remaining</h2>
        <p>
          Both sessions saw {money(sequence.opening[0])}. Portal waited for{" "}
          {sequence.blockedBy} to release the row.
        </p>
        <Facts
          rows={[
            ["While Wallet held the lock", money(sequence.during.remaining)],
            ["After Wallet committed", money(sequence.released.remaining)],
            ["After Portal committed", money(sequence.final.remaining)],
          ]}
        />
      </section>
      <section className="rv-sheet">
        <small>PAYMENT-482 · Recorded journal</small>
        {sequence.final.journal.map(
          ([id, channel, requested, seen, approved, after]) => (
            <div key={id}>
              <h3>
                {id} · {channel} credited {money(approved)}
              </h3>
              <p>
                The {money(requested)} request was approved against{" "}
                {money(seen)}. The balance went from {money(after + approved)}{" "}
                to {money(after)}.
              </p>
            </div>
          ),
        )}
        <p className="rv-note">
          The lock delayed the second write. Portal still used its earlier
          approval. Try <b>At update</b> to recheck the limit while holding the
          row lock.
        </p>
      </section>
    </div>
  );
}

function Bill() {
  return (
    <div className="rv-columns">
      <section className="rv-ink">
        <small>B74709 · Qwen 3.5 27B</small>
        <h2>{dollars(proposal.expected)} suggested</h2>
        <p>
          The model proposed this additional test after reviewing the original
          receipt. The test uses {proposal.value} units.
        </p>
        <pre>{rawProposal}</pre>
      </section>
      <section className="rv-sheet">
        <small>Independent tariff · Integer cents</small>
        <h2>{dollars(bill.rule)} required</h2>
        <Facts
          rows={[
            ["Units 1–50", "50 × 7¢ = $3.50"],
            ["Units 51–100", "50 × 11¢ = $5.50"],
            ["Units 101–150", "50 × 17¢ = $8.50"],
          ]}
        />
        <p>
          The proposed expectation fails on both programs. The corrected test
          accepts the reference at {dollars(bill.control)} and rejects the
          changed program at {dollars(bill.fault)}.
        </p>
        <pre>
          assertEquals({bill.rule}, bill({proposal.value}))
        </pre>
      </section>
    </div>
  );
}

function Decision() {
  return (
    <div className="rv-columns">
      <section className="rv-ink">
        <small>Practice release · Reviewer’s call</small>
        <h2>Hold for a database check</h2>
        <p>
          The final question combines three independent cases. In this scenario,
          only a simulation of the refund repair is available.
        </p>
        <Facts
          rows={[
            ["Rebate repair", repair.passed + " of 3 passed"],
            [
              "Corrected billing test",
              dollars(bill.control) + " vs " + dollars(bill.fault),
            ],
            [
              "Refund before repair",
              money(sequence.final.remaining) + " remaining",
            ],
          ]}
        />
      </section>
      <section className="rv-sheet">
        <small>What would change the call?</small>
        <h3>Verify the actual write</h3>
        <p>
          Run both writer orders on the intended repair. Confirm that valid
          splits succeed, excess credits are declined and a rollback leaves no
          journal entry.
        </p>
        <p>
          The refund lab has separate guarded PostgreSQL examples. They
          demonstrate the check you would ask for. They cannot certify this
          hypothetical release.
        </p>
        <div className="rv-actions">
          {observations.slice(0, 4).map((item) => (
            <a className="rv-trace-link" key={item.id} href={"#" + item.id}>
              {item.label}
            </a>
          ))}
        </div>
      </section>
    </div>
  );
}

export function Evidence({
  record,
  offline,
  query,
}: {
  record: RecordId;
  offline: boolean;
  query: string;
}) {
  const java =
    record.id === "evidence-build" || record.id === "evidence-assertion";
  const test = record.id === "evidence-bill";
  const view = record.id === "evidence-build" ? "candidate" : "regression";
  return (
    <main
      className="rv14 rv-evidence"
      aria-labelledby="evidence-title"
      data-exercise={record.id}
      tabIndex={-1}
    >
      <div className="rv-title">
        <a href="#case-review">
          <ArrowLeft aria-hidden="true" />
          Back to my review
        </a>
        <span>Release Intelligence · Recorded evidence</span>
      </div>
      <div className="rv-body">
        <h1 id="evidence-title">{record.title}</h1>
        {record.id === "evidence-build" ? (
          <Build />
        ) : record.id === "evidence-assertion" ? (
          <Assertion />
        ) : record.id === "evidence-refund" ? (
          <Refund />
        ) : test ? (
          <Bill />
        ) : (
          <Decision />
        )}
        <div className="rv-actions">
          <a
            className="rv-trace-link"
            href={
              java
                ? offline
                  ? "#system-trace"
                  : "/architecture" + query
                : test
                  ? "#model-test"
                  : "#race"
            }
          >
            {java
              ? "Trace the architecture"
              : test
                ? "Fix an AI test"
                : "Race the refunds"}{" "}
            <ArrowRight aria-hidden="true" />
          </a>
          {java && (
            <a
              className="rv-trace-link"
              href={(offline ? "" : "/regression" + query) + "#rebate-" + view}
            >
              Inspect the {view === "candidate" ? "green" : "failing"} build{" "}
              <ArrowRight aria-hidden="true" />
            </a>
          )}
        </div>
        <section className="rv-code" aria-label="Implementation">
          <h3>Behind this result</h3>
          <p>
            Open the exact lines on GitHub in a new tab. The recorded results
            above work offline.
          </p>
          <ul>
            {record.code.map((entry) => (
              <li key={entry.url}>
                <ProjectLink href={entry.url}>{entry.label}</ProjectLink>
                <code>
                  {entry.file} · {entry.lines}
                </code>
              </li>
            ))}
          </ul>
        </section>
        <details>
          <summary>Source records</summary>
          <p>
            Follow a link to the recorded data on GitHub or use the file path
            and JSON pointer in your local copy.
          </p>
          {record.sources.map(({ file, pointer, label, url }) => (
            <div key={file + pointer}>
              <ProjectLink href={url}>{label}</ProjectLink>
              <pre>
                {file}#{pointer}
              </pre>
            </div>
          ))}
        </details>
      </div>
    </main>
  );
}
