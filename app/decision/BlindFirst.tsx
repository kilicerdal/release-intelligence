import { useState } from "react";
import { ArrowDown, ArrowRight, RotateCcw } from "lucide-react";
import pilot from "../../evaluation/v12.2/blind-first/report.json";
import follow from "../../evaluation/v12.2/template/report.json";
import visible from "../../evaluation/v12/challenge/report.json";
import { usd } from "../release";
import styles from "./blind-first.module.css";

const earlier = pilot.previous;
const fresh = follow.fresh;
const separating = fresh.rows.filter((r) => r.test.suggested?.detects).length;
const panels = [earlier, pilot.fresh, fresh];
const policies = [
  ["model", "AI only", "Use the recorded model recommendation."],
  [
    "rules",
    "Rules only",
    "Require the program and test to match the independent calculation.",
  ],
  [
    "hybrid",
    "Hybrid",
    "Require agreement with the rules and a correct model approval.",
  ],
] as const;
const names = ["Visible amounts", "Blind pilot", "Blind follow-up"];
const describe = [
  "Retrospective comparison. The model saw the program and test amounts before it answered. Holds and referrals both count as reviews.",
  "The first prompt requested cite. All 24 blind replies used id instead. The strict parser rejected them and no amount was carried forward. Every missed approval counts.",
  "A separate sample used explicit JSON keys. The same parser checked both rounds. The model had to commit an amount before seeing either output.",
];

export function CompareLink() {
  return (
    <button
      type="button"
      className={styles.jump}
      onClick={() => {
        const target = document.getElementById("policy-results");
        target?.focus({ preventScroll: true });
        target?.scrollIntoView({ block: "start" });
      }}
    >
      Compare AI with rules <ArrowDown aria-hidden="true" />
    </button>
  );
}

function Comparison() {
  const [index, choose] = useState(0);
  const panel = panels[index],
    diff = panel.differences.length;
  return (
    <section className="dc-card" aria-labelledby="policy-results">
      <span className="dc-kicker">Decision quality · Local Qwen 3.5 27B</span>
      <h2 id="policy-results" className={styles.target} tabIndex={-1}>
        Did AI improve the decision?
      </h2>
      <div role="group" aria-label="Study panel" className={styles.tabs}>
        {panels.map((p, i) => (
          <button
            key={i}
            type="button"
            aria-pressed={index === i}
            onClick={() => choose(i)}
          >
            {names[i]} · {p.n}
          </button>
        ))}
      </div>
      <p className={styles.muted}>{describe[index]}</p>
      <div className={styles.policies}>
        {policies.map(([key, name, method]) => {
          const score = panel.policies[key];
          return (
            <div key={key} data-policy={key} className={styles.policy}>
              <h3>{name}</h3>
              <p>{method}</p>
              <div className={styles.total}>
                <b>{score.approved}</b> of {panel.n} approved
              </div>
              <dl>
                <div>
                  <dt>Unsafe approvals</dt>
                  <dd data-alert={score.unsafe > 0}>{score.unsafe}</dd>
                </div>
                <div>
                  <dt>Reviews and holds</dt>
                  <dd>{score.referred}</dd>
                </div>
                <div>
                  <dt>Unnecessary reviews</dt>
                  <dd data-alert={score.unnecessary > 0}>
                    {score.unnecessary}
                  </dd>
                </div>
              </dl>
            </div>
          );
        })}
      </div>
      <p className={styles.finding} aria-live="polite">
        {diff === 0
          ? `Rules and hybrid approved the same ${panel.policies.rules.approved} charges and referred the same ${panel.policies.rules.referred}.`
          : `The hybrid policy sent ${diff} additional correct charges to review. Rules alone caught every faulty charge in this sample.`}
      </p>
      <details>
        <summary>How to read the counts</summary>
        <p>
          Each count represents a synthetic receipt. Under both blind protocols
          the AI needs two valid replies and a PASS. An invalid reply requires
          human review. A correct charge and matching test sent to review count
          as one unnecessary review. The approval rules are advisory.
        </p>
        <p>
          The samples differ. Changing the prompt and changing the examples at
          the same time prevents a causal comparison between the two trials.
          Scripted controls never enter these totals.
        </p>
        {diff > 0 && (
          <p>Additional referrals · {panel.differences.join(", ")}</p>
        )}
      </details>
    </section>
  );
}

const amount = (n: number | null) => (n === null ? "Invalid reply" : usd(n));
const location = (s: string | null) =>
  s === null
    ? "Invalid reply"
    : ({ PROGRAM: "Program", TEST: "Test", BOTH: "Both", NEITHER: "Neither" }[
        s
      ] ?? s);

function Trial() {
  const [idx, pick] = useState(0),
    [revealed, show] = useState(false);
  const row = fresh.rows[idx],
    probe = row.test;
  const rule = visible.rows.find((r) => r.family === row.family)!.rule;
  return (
    <div className={styles.trial}>
      <label>
        Blind receipt
        <select
          value={idx}
          onChange={(e) => {
            pick(Number(e.target.value));
            show(false);
          }}
        >
          {fresh.rows.map((r, i) => (
            <option value={i} key={r.id}>
              {r.id} · {r.family}
            </option>
          ))}
        </select>
      </label>
      <div className={styles.sideBySide}>
        <div>
          <span className="dc-kicker">01 · Before seeing the outputs</span>
          <h3>{row.inputs}</h3>
          <p>{rule}</p>
          <dl>
            <div>
              <dt>Locked calculation</dt>
              <dd>{amount(row.blind)}</dd>
            </div>
            <div>
              <dt>Model’s {row.label}</dt>
              <dd>{row.answer ?? "Invalid"}</dd>
            </div>
          </dl>
        </div>
        <div className={styles.reveal}>
          <span className="dc-kicker">02 · Investigation</span>
          <div aria-live="polite">
            {revealed ? (
              <dl>
                <div>
                  <dt>Program / test</dt>
                  <dd>
                    {usd(row.observed)} / {usd(row.asserted)}
                  </dd>
                </div>
                <div>
                  <dt>Independent result</dt>
                  <dd>{usd(row.correct)}</dd>
                </div>
                <div>
                  <dt>Correct {row.label}</dt>
                  <dd>{row.witness}</dd>
                </div>
                <div>
                  <dt>Model identified</dt>
                  <dd>{location(row.fault)}</dd>
                </div>
                <div>
                  <dt>Actual fault</dt>
                  <dd>{location(row.source)}</dd>
                </div>
              </dl>
            ) : (
              <p>
                The amount is locked. Did the program, its test or both get the
                charge wrong?
              </p>
            )}
          </div>
          <button
            type="button"
            aria-controls="trial-test"
            aria-expanded={revealed}
            onClick={() => show(!revealed)}
          >
            {revealed ? (
              <>
                Hide the evidence <RotateCcw aria-hidden="true" />
              </>
            ) : (
              <>
                Reveal program and test <ArrowRight aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </div>
      <div id="trial-test" className={styles.probe} hidden={!revealed}>
        <span className="dc-kicker">03 · Recorded test execution</span>
        <h3>
          {probe.useful
            ? "The suggested test exposes the defect."
            : probe.suggested?.detects
              ? "The input exposes a difference. The expected amount is wrong."
              : "The suggestion did not distinguish the two programs."}
        </h3>
        {probe.suggested ? (
          <p>
            Change {probe.field} from {probe.current} to {probe.suggested.value}
            . The model expected {amount(probe.prediction)}. The correct program
            returned {usd(probe.suggested.correct)} and the faulty program
            returned {usd(probe.suggested.faulty)}.
          </p>
        ) : (
          <p>
            The suggestion did not provide a valid, unused input for this
            receipt. No generated code was run.
          </p>
        )}
        <p>
          The nearest allowed edit used {probe.field} = {probe.nearest.value}.
          It {probe.nearest.detects ? "caught" : "missed"} the same defect. Only
          the single input changed in each test.
        </p>
      </div>
    </div>
  );
}

export function BlindFirst() {
  return (
    <>
      <Comparison />
      <section className="dc-card" aria-labelledby="trial-heading">
        <span className="dc-kicker">
          Blind follow-up · {fresh.n} new charges · Two rounds
        </span>
        <h2 id="trial-heading">What did the model contribute?</h2>
        <p>
          All {fresh.n} calculations were sealed before the program and test
          amounts were revealed. The model calculated {fresh.exact} correct
          amounts and held all {fresh.n} receipts for review.
        </p>
        <div className={styles.metrics}>
          {[
            [
              "Explanation",
              fresh.explained,
              "Correct total and one checkable arithmetic step",
              fresh.n,
            ],
            [
              "Investigation",
              fresh.diagnosed,
              "Identified the exact fault location, including no fault",
              fresh.n,
            ],
            [
              "Test suggestion",
              fresh.useful,
              "A new input with the right expectation exposed the defect",
              fresh.nearest,
            ],
          ].map(([name, n, text, reference]) => (
            <div key={name}>
              <h3>{name}</h3>
              <b>
                {n} / {fresh.n}
              </b>
              <p>{text}.</p>
              <span>
                {name === "Test suggestion" ? "Nearest edit" : "Rules"} ·{" "}
                {reference} / {fresh.n}
              </span>
            </div>
          ))}
        </div>
        <p className={styles.finding}>
          In {separating} of {fresh.n} cases, the proposed input produced
          different results in the two programs. The model supplied the wrong
          expected amount every time. The suggestions added no detections over
          the nearest edit.
        </p>
        <details>
          <summary>What the experiment measured</summary>
          <p>
            The independent rules supply a total, an intermediate count or sum,
            and the expected fault location by comparing both amounts.
            Explanations are scored on arithmetic. No one graded writing style.
          </p>
          <p>
            The runner checks one proposed input change using two correct
            implementations and a known faulty implementation. The rules
            baseline tries the nearest unused value, preferring an increase on
            ties. Searching every allowed edit found a useful test for{" "}
            {fresh.sweep} cases. The examples cover four seeded fault types.
          </p>
          <p>
            Invalid calculations · {fresh.invalidBlind}. Invalid follow-up
            replies · {fresh.invalidReview}. Every receipt stays in the
            denominator. The failed pilot used a different set of charges and
            remains visible in the policy comparison.
          </p>
        </details>
        <Trial />
      </section>
    </>
  );
}
