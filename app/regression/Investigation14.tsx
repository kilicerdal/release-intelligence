"use client";

import { useId, useState } from "react";
import evidence from "../../evaluation/v14/java/parcel.json";

const { builds, rules, programs, suites } = evidence;
type Revision = keyof typeof builds;
type Build = (typeof builds)[Revision];
type Choice<T extends string> = readonly [T, string];
const cents = (amount: number) => "$" + (amount / 100).toFixed(2);
const tabs = [
  ["matrix", "Cross the builds"],
  ["quality", "Inspect the test"],
  ["repair", "Check the fix"],
  ["rule", "Review the rule"],
  ["history", "Trace the history"],
] as const;
const labels: Record<Revision, string> = {
  original: "Original",
  changed: "Code changed",
  expectation: "Test changed",
  masked: "Both changed",
  weak: "Assertion removed",
  circular: "Circular assertion",
  missing: "500 g removed",
  restored: "Check restored",
  wide: "Wider fix",
  extra: "501 g added",
  repair: "Correct fix",
  renamed: "Method renamed",
  split: "Split by rate",
  merged: "Methods merged",
};
const history = [
  "original",
  "changed",
  "weak",
  "missing",
  "restored",
  "wide",
  "extra",
  "repair",
  "renamed",
  "split",
  "merged",
] as const;
const cases = [
  ["unapproved", "Proposed rule"],
  ["intentional", "Approved rule"],
  ["outdated", "Earlier test"],
  ["accidental", "Unchanged rule"],
] as const;
const row500 = (b: Build) => b.rows.find((r) => r.grams === 500);
const readProgram = (b: Build) => programs[b.program as keyof typeof programs];
const rate = (b: Build) =>
  readProgram(b)
    .split("\n")
    .find((line) => line.includes("return "))!
    .trim();
const readTest = (b: Build) => suites[b.suite as keyof typeof suites];

function Choices<T extends string>({
  title,
  choices,
  active,
  onChoose,
}: {
  title: string;
  choices: ReadonlyArray<Choice<T>>;
  active: T;
  onChoose: (id: T) => void;
}) {
  return (
    <div className="p14-picks" role="group" aria-label={title}>
      {choices.map(([key, label]) => (
        <button
          type="button"
          key={key}
          aria-pressed={active === key}
          onClick={() => onChoose(key)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

function Verdict({
  run,
  decision = run.review.decision,
}: {
  run: Build;
  decision?: string;
}) {
  return (
    <div className="p14-verdict" data-verdict={decision} role="status">
      <strong>{decision === "BLOCK" ? "Block release" : "Human review"}</strong>
      <span>
        {run.passed} of {run.rows.length} passed · Maven exit {run.mavenExit}
      </span>
    </div>
  );
}
function Receipt({ run }: { run: Build }) {
  const [shown, show] = useState(false);
  const id = useId();
  return (
    <div className="p14-receipt">
      <button
        type="button"
        onClick={() => show(!shown)}
        aria-expanded={shown}
        aria-controls={id}
      >
        {shown ? "Hide" : "Inspect"} source and Git revision ·{" "}
        {run.revision.slice(0, 8)}
      </button>
      <div id={id} hidden={!shown}>
        <p>
          Git <code>{run.revision}</code>
        </p>
        <p>
          Test file SHA-256 <code>{run.testSha256}</code>
        </p>
        <p>Changed files · {run.changed.join(" · ")}</p>
        <pre>
          <code>
            {readProgram(run)}
            {"\n"}
            {readTest(run)}
          </code>
        </pre>
      </div>
    </div>
  );
}
function Builds() {
  const [key, select] = useState<Revision>("masked");
  const run = builds[key];
  const [change] = evidence.cross;
  const amount = row500(run)!;
  return (
    <>
      <div className="p14-pair">
        <div>
          <h3>Two green builds hide a price change</h3>
          <p>
            The test changed its expected charge for {change.grams} g from{" "}
            {cents(change.previous)} to {cents(change.current)}. Select a cell
            to pair one program with one test suite.
          </p>
          <table
            aria-label="Maven results for four combinations"
            className="p14-matrix"
          >
            <thead>
              <tr>
                <th scope="col">Program</th>
                <th scope="col">Old tests</th>
                <th scope="col">New tests</th>
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ["original", "expectation"],
                  ["changed", "masked"],
                ] as const
              ).map(([a, b], i) => (
                <tr key={a}>
                  <th scope="row">{i ? "New code" : "Old code"}</th>
                  {[a, b].map((k) => (
                    <td key={k}>
                      <button
                        type="button"
                        aria-pressed={key === k}
                        data-fail={!!builds[k].mavenExit}
                        onClick={() => select(k)}
                      >
                        <strong>{builds[k].mavenExit ? "Fail" : "Pass"}</strong>
                        <span>{builds[k].passed} / 3</span>
                        <span className="p14-access"> · {labels[k]}</span>
                      </button>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="p14-focus">
          <span className="p14-tag">{labels[key]} · 500 g</span>
          <pre>
            <code>{rate(run)}</code>
          </pre>
          <dl>
            {[
              ["Approved", rules.old.lightCents],
              ["Test expects", amount.expected],
              ["Charged", amount.actual],
            ].map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{cents(Number(v))}</dd>
              </div>
            ))}
          </dl>
          <Verdict run={run} />
          <p>
            {key === "masked"
              ? "Program and test agree. The price increase still needs an approved rule change."
              : run.review.reasons.join(" ") ||
                "The original code and test agree with the approved tariff."}
          </p>
        </div>
      </div>
      <Receipt run={run} />
    </>
  );
}

function Quality() {
  const [id, set] = useState<"weak" | "circular" | "missing" | "restored">(
    "weak",
  );
  const run = builds[id];
  const text = {
    weak: "The method runs and prints the charge. Nobody compares it with the expected price.",
    circular:
      "The method that calculates the charge also supplies the expected price. The same defect affects both sides.",
    missing:
      "Only 499 g and 502 g ran. JUnit reused the second index for 502 g. The required 500 g check is absent.",
    restored:
      "The independent expectation is back. JUnit rejects the $8 charge at 500 g.",
  };
  const lines = readTest(run)
    .split("\n")
    .filter(
      (line) =>
        line.includes("@CsvSource") ||
        line.includes("int expected =") ||
        line.includes("int actual") ||
        line.includes("assertEquals"),
    );
  return (
    <>
      <h3>What did the passing tests prove?</h3>
      <p>
        All four runs use the same changed code. Compare the assertion and the
        weights it actually checks.
      </p>
      <Choices
        title="Test evidence"
        active={id}
        onChoose={set}
        choices={[
          ["weak", "No assertion"],
          ["circular", "Circular assertion"],
          ["missing", "Missing weight"],
          ["restored", "Restore the check"],
        ]}
      />
      <div className="p14-pair">
        <div>
          <pre>
            <code>{lines.map((line) => line.trim()).join("\n")}</code>
          </pre>
          <p>{text[id]}</p>
        </div>
        <div className="p14-focus">
          <Verdict run={run} />
          <p>{run.review.reasons.join(" ")}</p>
          <p>
            Weights tested · {run.rows.map((r) => r.grams + " g").join(", ")}
          </p>
        </div>
      </div>
      <Receipt run={run} />
    </>
  );
}

function Repair() {
  const [id, set] = useState<"wide" | "extra" | "repair">("wide");
  const run = builds[id];
  const extra = evidence.additional;
  return (
    <>
      <h3>Does the fix go one gram too far?</h3>
      <p>
        Including 501 g in the cheaper band fixes 500 g. Check the first weight
        that should cost more.
      </p>
      <Choices
        title="Repair comparison"
        active={id}
        onChoose={set}
        choices={[
          ["wide", "Original tests"],
          ["extra", "Add the 501 g test"],
          ["repair", "Correct the cutoff"],
        ]}
      />
      <div className="p14-pair">
        <div>
          <table aria-label="Parcel charges">
            <thead>
              <tr>
                {["Weight", "Expected", "Charged", "Result"].map((t) => (
                  <th key={t} scope="col">
                    {t}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {run.rows.map((r) => (
                <tr key={r.grams} data-fail={r.outcome === "failure"}>
                  <th scope="row">{r.grams} g</th>
                  <td>{cents(r.expected)}</td>
                  <td>{cents(r.actual)}</td>
                  <td>{r.outcome === "passed" ? "Pass" : "Fail"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="p14-focus">
          <Verdict run={run} />
          <pre>
            <code>{rate(run)}</code>
          </pre>
          <p>
            {id === "wide"
              ? "All three checks pass. There is no evidence at 501 g."
              : id === "extra"
                ? "The same code undercharges by " +
                  cents(extra.expected - extra.actual) +
                  ". One added parameter changed the recommendation."
                : "The expanded suite now passes with the corrected cutoff. Human review still applies."}
          </p>
          {id === "extra" && <code>{extra.test}</code>}
        </div>
      </div>
      <Receipt run={run} />
    </>
  );
}

function Rule() {
  const [id, set] = useState<keyof typeof evidence.ruleReview>("unapproved");
  const review = evidence.ruleReview[id];
  const run = builds[review.build as Revision];
  const now = rules[review.rule as "old" | "proposal" | "approvedChange"];
  const test = row500(run)!;
  return (
    <>
      <h3>Which tariff applies?</h3>
      <p>
        Compare four review scenarios against the recorded builds. Approval here
        is a synthetic input.
      </p>
      <Choices
        title="Requirement history"
        choices={cases}
        active={id}
        onChoose={set}
      />
      <div className="p14-pair">
        <div>
          <table aria-label="Requirement revisions">
            <thead>
              <tr>
                <th scope="col">Rule</th>
                <th scope="col">Lower rate through</th>
                <th scope="col">Approved</th>
              </tr>
            </thead>
            <tbody>
              {[rules.old, now].map((r, i) => (
                <tr key={i}>
                  <th scope="row">
                    {i ? "Current" : "Prior"} · v{r.revision}
                  </th>
                  <td>{r.throughGrams} g</td>
                  <td>{r.approved ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            At 500 g the test expects {cents(test.expected)} and the program
            charges {cents(test.actual)}.
          </p>
          <pre>
            <code>{rate(run)}</code>
          </pre>
        </div>
        <div className="p14-focus">
          <span className="p14-tag">{review.classification}</span>
          <Verdict run={run} decision={review.decision} />
          <p>
            The approved lower rate ends at {review.activeThrough} g.{" "}
            {review.reasons.join(" ") ||
              "Both the test and code follow the revised rule."}
          </p>
        </div>
      </div>
      <Receipt run={run} />
    </>
  );
}

function Lineage() {
  const [id, set] = useState<(typeof history)[number]>("weak");
  const [confirmed, confirm] = useState(false);
  const run = builds[id];
  const old = evidence.maintenance;
  const delta = id === "original" ? null : evidence.lineage[id];
  return (
    <>
      <h3>Follow the test through Git</h3>
      <p>
        Choose a commit on the repair branch. Each step compares the method and
        parameter values with its parent.
      </p>
      <div className="p14-pair">
        <div role="group" aria-label="Parcel commits" className="p14-rail">
          {history.map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={id === key}
              onClick={() => set(key)}
            >
              <code>{builds[key].revision.slice(0, 7)}</code>
              {labels[key]}
            </button>
          ))}
        </div>
        <div>
          <div className="p14-focus">
            <span className="p14-tag">{labels[id]}</span>
            <Verdict run={run} />
            <p>
              {run.assertion === "removed"
                ? "The test lost its assertion."
                : run.assertion === "independent"
                  ? "The test uses the listed charge as its independent expectation."
                  : "The expectation needs review."}
            </p>
            {delta && (
              <>
                <p>
                  Methods ·{" "}
                  {delta.before.map((s) => s.split("::")[1]).join(" + ")} →{" "}
                  {delta.after.map((s) => s.split("::")[1]).join(" + ")}
                </p>
                {delta.missing.length > 0 && (
                  <p>Removed weight · {delta.missing.join(", ")} g</p>
                )}
                {delta.added.length > 0 && (
                  <p>Added weight · {delta.added.join(", ")} g</p>
                )}
                {delta.obligationsPreserved && (
                  <p>
                    All {delta.retained.length} weight and price pairs retained.
                  </p>
                )}
              </>
            )}
            {id === "renamed" && (
              <>
                <p>
                  Likely rename. Confirm the new method before carrying the
                  requirement forward.
                </p>
                <button
                  type="button"
                  aria-pressed={confirmed}
                  onClick={() => confirm(!confirmed)}
                >
                  {confirmed ? "Undo confirmation" : "Confirm rename"}
                </button>
                <p role="status">
                  Review mapping ·{" "}
                  {confirmed
                    ? evidence.rename.proposed
                    : evidence.rename.mapped}
                  . This choice stays in this view.
                </p>
              </>
            )}
          </div>
          <Receipt run={run} />
          <div className="p14-retired">
            <strong>Maintenance review · {old.id}</strong>
            <p>
              {old.reason} Confirm the replacement mapping to {old.replacement}{" "}
              before retiring <code>{old.method}</code>.
            </p>
          </div>
        </div>
      </div>
    </>
  );
}

export function Investigation14() {
  const [id, set] = useState<(typeof tabs)[number][0]>("matrix");
  const title = useId();
  return (
    <section data-investigation="parcel" aria-labelledby={title}>
      <span className="p14-tag">PARCEL-3 · 14 recorded Maven builds</span>
      <h2 id={title}>The $3 difference at 500 grams</h2>
      <p>
        Domestic parcels cost $5 through 500&nbsp;g and $8 above that, up to
        1,000&nbsp;g. The candidate passes every submitted test. Would you
        release it?
      </p>
      <Choices
        title="Parcel investigation"
        active={id}
        onChoose={set}
        choices={tabs}
      />
      <div className="p14-panel" data-panel={id}>
        {id === "matrix" ? (
          <Builds />
        ) : id === "quality" ? (
          <Quality />
        ) : id === "repair" ? (
          <Repair />
        ) : id === "rule" ? (
          <Rule />
        ) : (
          <Lineage />
        )}
      </div>
    </section>
  );
}
