import { useState } from "react";
import { ArrowRight, Calculator } from "lucide-react";
import report from "../../evaluation/v12/challenge/report.json";
import { usd } from "../release";
import { BlindFirst, CompareLink } from "./BlindFirst";

const samples = [report.rows, report.controls];
function example(cohort: number) {
  const rows = samples[cohort];
  const changed = rows.findIndex(
    (r) => r.before === "PASS" && r.after === "REVIEW",
  );
  return changed >= 0
    ? changed
    : Math.max(
        0,
        rows.findIndex((r) => r.triple),
      );
}
const { before, after, assumptions } = report;
const factor = (minutes: string, initial: number) =>
  minutes === "" ? initial : Number(minutes);
function Cost() {
  const [review, rate] = useState(""),
    [escape, cost] = useState("");
  const minutes = factor(review, assumptions.reviewMinutes);
  const loss = factor(escape, assumptions.escapeMinutes);
  const estimate = (s: typeof before) => s.reviews * minutes + s.unsafe * loss;
  const delta = estimate(before) - estimate(after);
  return (
    <section className="dc-card sc-cost">
      <div className="dc-kicker">
        Scenario calculator · Recorded replies only
      </div>
      <h2>What would an extra review cost?</h2>
      <p>
        Use illustrative minutes of work. Every review or hold takes time. An
        unsafe approval adds investigation and repair time. Adjust the estimates
        to match your workflow.
      </p>
      <div className="sc-price">
        {(
          [
            [review, rate, "Minutes per review", assumptions.reviewMinutes],
            [
              escape,
              cost,
              "Minutes per missed error",
              assumptions.escapeMinutes,
            ],
          ] as const
        ).map(([value, set, label, initial]) => (
          <label key={label}>
            {label}
            <input
              inputMode="numeric"
              type="text"
              maxLength={5}
              placeholder={String(initial)}
              value={value}
              onChange={(e) => {
                if (/^[0-9]{0,5}$/.test(e.target.value)) set(e.target.value);
              }}
            />
          </label>
        ))}
        <button
          onClick={() => {
            rate("");
            cost("");
          }}
        >
          Use defaults
        </button>
      </div>
      <div className="sc-scroll">
        <table>
          <caption>
            Workload for {report.n} replies · {minutes} min per review and{" "}
            {loss} min per missed error
          </caption>
          <thead>
            <tr>
              <th scope="col">Measure</th>
              <th scope="col">Original</th>
              <th scope="col">Independent</th>
            </tr>
          </thead>
          <tbody>
            {(
              [
                ["Unsafe approvals", before.unsafe, after.unsafe],
                ["Reviews and holds", before.reviews, after.reviews],
                ["Unnecessary reviews", before.unnecessary, after.unnecessary],
                [
                  "Unnecessary review minutes",
                  before.unnecessary * minutes,
                  after.unnecessary * minutes,
                ],
                [
                  "Missed error minutes",
                  before.unsafe * loss,
                  after.unsafe * loss,
                ],
                ["Total minutes", estimate(before), estimate(after)],
              ] as const
            ).map(([title, a, b]) => (
              <tr key={title}>
                <th scope="row">{title}</th>
                <td>{a}</td>
                <td>{b}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p aria-live="polite" className="sc-cost-result">
        {delta === 0
          ? "Same modeled workload"
          : Math.abs(delta) +
            " " +
            (delta > 0 ? "fewer" : "more") +
            " modeled minutes after recalculation"}
      </p>
      <p className="sc-caption">
        Total = all reviews × {minutes} + unsafe approvals × {loss}. Unnecessary
        reviews are a subset of all reviews and holds. Blank fields use the
        defaults.
      </p>
    </section>
  );
}
export function Counsel() {
  const [cohort, panel] = useState(0),
    [selected, choose] = useState(() => example(0));
  const [shown, show] = useState(1);
  const rows = samples[cohort],
    row = rows[selected];
  const done = shown >= row.steps.length;
  const redirected = row.before !== row.after;
  return (
    <>
      <section className="sc-lead">
        <div>
          <span className="dc-kicker">Local Qwen 3.5 27B · Four new rules</span>
          <h2>Can three matching answers be wrong?</h2>
          <p>
            One program, one test and one model can repeat the same mistake.
            Recalculate the amount from the rule alone. This advisory experiment
            cannot approve a release.
          </p>
          <CompareLink />
        </div>
        <div className="sc-tally">
          <b>
            {report.exact} / {report.n}
          </b>{" "}
          Exact replies
        </div>
      </section>
      <section className="dc-card">
        <div className="sc-select">
          <label>
            Evidence source
            <select
              value={cohort}
              onChange={(e) => {
                const k = Number(e.target.value);
                panel(k);
                choose(example(k));
                show(1);
              }}
            >
              <option value={0}>Local model · {report.n} replies</option>
              <option value={1}>
                Simulated controls · {report.controls.length} cases
              </option>
            </select>
          </label>
          <label>
            Charge receipt
            <select
              value={selected}
              onChange={(e) => {
                choose(Number(e.target.value));
                show(1);
              }}
            >
              {rows.map((r, i) => (
                <option key={r.id} value={i}>
                  {r.id} · {r.family}
                  {r.before !== r.after
                    ? " · diverted"
                    : r.triple
                      ? " · shared error"
                      : ""}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="sc-reason" key={cohort + "-" + selected}>
          <div className="sc-facts">
            <span className="dc-kicker">
              {cohort
                ? "Scripted control · Outside model scores"
                : "First model reply"}{" "}
              · {row.id}
            </span>
            <h2>{row.family}</h2>
            <p>{row.rule}</p>
            <p>
              <b>{row.inputs}</b>
            </p>
            {[
              ["Program", usd(row.observed)],
              ["Test expects", usd(row.asserted)],
              [
                cohort ? "Simulated answer" : "Model · " + row.action,
                row.calculated === null ? "Invalid" : usd(row.calculated),
              ],
            ].map(([label, value]) => (
              <div key={label} className="dc-line">
                <span>{label}</span>
                <b>{value}</b>
              </div>
            ))}
            <div className="dc-line">
              <span>Original check</span>
              <b>{row.before}</b>
            </div>
          </div>
          <div className="sc-math">
            <span className="dc-kicker">
              <Calculator />
              Independent calculation
            </span>
            <ol>
              {row.steps.slice(0, shown).map((line, i) => (
                <li key={i}>
                  <b>{i + 1}</b>
                  {line}
                </li>
              ))}
            </ol>
            <div aria-live="polite">
              {done && (
                <div className="sc-reasoning">
                  <span>Rule result · {usd(row.independent)}</span>
                  <strong>
                    {redirected
                      ? row.before + " → " + row.after
                      : "Decision stays " + row.after}
                  </strong>
                  <p>{row.reason}</p>
                </div>
              )}
            </div>
            <button onClick={() => show(done ? 1 : shown + 1)}>
              {done ? "Replay calculation" : "Next calculation step"}{" "}
              <ArrowRight />
            </button>
          </div>
        </div>
      </section>
      <Cost />
      <BlindFirst />
    </>
  );
}
