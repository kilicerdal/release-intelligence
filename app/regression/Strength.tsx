import { useState } from "react";
import study from "../../evaluation/v13.3/strength.json";

type Case = keyof typeof study.cases;
const revision = ["Baseline", "Change", "Repair"];

function Method({ source }: { source: string }) {
  const lines = source.trimEnd().replace(/^    /gm, "").split("\n");
  return (
    <code>
      {lines.map((line, index) => (
        <span key={index}>
          {index > 0 && "\n"}
          {line.trimStart().startsWith("assert") ? <mark>{line}</mark> : line}
        </span>
      ))}
    </code>
  );
}

function Rounding() {
  return (
    <div>
      <h3>Which rounding rule changed?</h3>
      <p>
        A 105¢ purchase catches both incorrect rules. At 115¢, half even rounds
        11.5¢ up to the even 12¢. Only half down still underpays.
      </p>
      <table aria-label="Recorded rebates in cents">
        <thead>
          <tr>
            <th scope="col">Spend</th>
            <th scope="col">Half up</th>
            <th scope="col">Half even</th>
            <th scope="col">Half down</th>
          </tr>
        </thead>
        <tbody>
          {study.rounding.map((row) => (
            <tr key={row.purchaseCents}>
              <th scope="row">{row.purchaseCents}¢</th>
              {(["halfUp", "halfEven", "halfDown"] as const).map((rule) => {
                const short = row[rule] < row.halfUp;
                return (
                  <td key={rule} data-short={short}>
                    {row[rule]}¢{short && " (low)"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Evidence({ id }: { id: Case }) {
  const { test, weak, strong, sweep } = study.cases[id];
  const [check, setCheck] = useState(false);
  const variant = check ? strong : weak;
  const change = variant.runs[1];
  const rebate = id === "REBATE-7";
  const unit = rebate ? "¢" : "";
  const expected = String(variant.runs[0].actual) + unit;
  const observed = String(change.actual) + unit;
  return (
    <div className="strength-body">
      <h2>One assertion makes the difference</h2>
      <p>
        We deliberately changed the Java
        {rebate ? " rounding rule" : " due date comparison"}. Compare the
        recorded Maven results with one line removed. The test name and input
        stay the same.
      </p>
      <div className="strength-grid">
        <div>
          <div role="group" aria-label="JUnit assertion">
            {[false, true].map((enabled) => (
              <button
                key={String(enabled)}
                type="button"
                aria-pressed={enabled === check}
                onClick={() => setCheck(enabled)}
              >
                Assertion <span>{enabled ? "present" : "removed"}</span>
              </button>
            ))}
          </div>
          <div className="strength-code">
            <b>{test}</b>
            <Method source={variant.method} />
            <span title={variant.testSourceSha256}>
              Test file SHA-256 · {variant.testSourceSha256.slice(0, 16)}…
            </span>
          </div>
        </div>
        <div>
          <div role="status">
            <h3 data-short={variant.classification === "SURVIVED"}>
              {variant.classification === "SURVIVED"
                ? "Mutation survived"
                : "Mutation detected"}
            </h3>
            <p>
              {check
                ? `JUnit expected ${expected} and got ${observed}. The assertion fails only on the changed revision.`
                : `The test prints ${observed} but never checks for ${expected}. All three tests pass with the defect in place.`}
            </p>
          </div>
          <table aria-label="Recorded mutation results">
            <thead>
              <tr>
                <th scope="col">Build</th>
                <th scope="col">{rebate ? "Rebate" : "Overdue"}</th>
                <th scope="col">Tests passed</th>
              </tr>
            </thead>
            <tbody>
              {variant.runs.map((run, index) => (
                <tr key={run.id}>
                  <th scope="row">{revision[index]}</th>
                  <td>
                    {String(run.actual)}
                    {unit}
                  </td>
                  <td data-short={run.boundary === "failure"}>
                    {run.passed} / {run.passed + run.failed}
                    {run.failed > 0 && " · fail"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className={rebate ? "strength-grid" : "strength-range"}>
        <div>
          <h3>
            {sweep.observations.toLocaleString("en-US")} inputs per revision
          </h3>
          <p>
            {rebate
              ? "We checked every purchase amount from 0¢ through 10,000¢ against the required half-up rule."
              : "For every due date in 2028, we checked returns one day early, on time and one day late."}
          </p>
          <table aria-label="Wrong answers in the input range">
            <thead>
              <tr>
                <th scope="col">Baseline</th>
                <th scope="col">Change</th>
                <th scope="col">Repair</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>{sweep.baseline} wrong</td>
                <td data-short>{sweep.candidate} wrong</td>
                <td>{sweep.repair} wrong</td>
              </tr>
            </tbody>
          </table>
          {"halfDown" in sweep && (
            <p>
              Across the same range, a separate half-down control underpaid on{" "}
              {sweep.halfDown.toLocaleString("en-US")} purchases.
            </p>
          )}
        </div>
        {rebate && <Rounding />}
      </div>
    </div>
  );
}

export function Strength({ rebate }: { rebate: boolean }) {
  const id = rebate ? "REBATE-7" : "LOAN-14";
  const [open, setOpen] = useState(false);
  return (
    <details
      data-strength={id}
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary>How strong is this test?</summary>
      {open && <Evidence id={id} />}
    </details>
  );
}
