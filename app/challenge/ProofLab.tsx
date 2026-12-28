import { useState } from "react";
import { Check, CircleAlert, RotateCcw } from "lucide-react";
import { allEvidence, analyze, sources } from "./evidence14";

const names = (indices: number[]) =>
  indices.map((i) => sources[i][0]).join(" + ");
export function ProofLab() {
  const [set, select] = useState(allEvidence);
  const { complete, statuses, options, minimum, redundant } = analyze(set);
  const choose = (ids: number[]) =>
    select(ids.reduce((mask, i) => mask | (1 << i), complete ? 0 : set));
  return (
    <>
      <header className="rv-heading">
        <small>REBATE-7 · Evidence experiment</small>
        <h2>What can you still prove?</h2>
        <p>
          Remove a report from this copy of a repaired release. Then remove the
          execution trace. Watch the claim about the underpayment lose its last
          supporting observation.
        </p>
      </header>
      <div className="rv-columns">
        <section className="rv-sheet">
          <div className="rv-bar">
            <h3>Evidence in review</h3>
            <button className="rv-subtle" onClick={() => select(allEvidence)}>
              <RotateCcw />
              Restore all
            </button>
          </div>
          <fieldset className="rv-sources">
            <legend className="rv-hidden">Include evidence</legend>
            {sources.map(([title, text], i) => (
              <label key={title}>
                <input
                  type="checkbox"
                  checked={!!(set & (1 << i))}
                  onChange={() => select(set ^ (1 << i))}
                />
                <span>
                  <b>{title}</b>
                  <span>{text}</span>
                </span>
              </label>
            ))}
          </fieldset>
          <button onClick={() => select(0)}>Clear evidence</button>
        </section>
        <section className="rv-sheet">
          <small>Four required claims</small>
          <div role="status" className={complete ? "rv-good" : "rv-care"}>
            <h3>
              {complete
                ? "Evidence supports review"
                : "Hold for missing evidence"}
            </h3>
            <p>
              {statuses.filter((s) => s.met).length} of 4 supported ·{" "}
              {complete ? "Minimum set" : "Minimum to restore"} · {minimum}{" "}
              items
            </p>
          </div>
          <ul className="rv-claims">
            {statuses.map((s) => (
              <li key={s.name}>
                {s.met ? (
                  <Check aria-label="Supported" />
                ) : (
                  <CircleAlert aria-label="Unsupported" />
                )}
                <div>
                  <strong>{s.name}</strong>
                  {!s.met && (
                    <p>Restore {s.repairs.map(names).join(" or ")}.</p>
                  )}
                </div>
              </li>
            ))}
          </ul>
          <h3>
            {complete
              ? "Smallest sufficient sets"
              : "Shortest ways to restore support"}
          </h3>
          <p>
            Checked every subset of eight records. Choose a set to{" "}
            {complete ? "isolate it" : "restore only the missing items"}.
          </p>
          {options.map((items, i) => (
            <button
              key={items.join("-")}
              className="rv-option"
              onClick={() => choose(items)}
            >
              <span>{i + 1}</span>
              {names(items)}
            </button>
          ))}
          {complete && (
            <p>
              {redundant.length
                ? "Individually optional · " +
                  names(redundant) +
                  ". Remove one at a time."
                : "Each remaining record is required."}
            </p>
          )}
        </section>
      </div>
      <details className="rv-sheet">
        <summary>Why these four claims?</summary>
        <p>
          This exercise requires a contract, the exact revisions, a named
          assertion, a passing repair and a separate input sweep. The failure
          report or the observed output of the weakened test can demonstrate the
          original error. A green build that omitted the tie cannot substitute
          for either. The independent sweep covers whole cents through $100. All
          claims must hold within this example. No real record or deployment
          changes.
        </p>
      </details>
    </>
  );
}
