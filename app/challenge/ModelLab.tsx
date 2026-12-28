import { BlindStudy } from "./BlindStudy";
import { useState, useRef, useLayoutEffect, type FormEvent } from "react";
import { ArrowRight, RotateCcw } from "lucide-react";
import captures from "../../evaluation/v14/local-replies.json";
import measured from "../../evaluation/v14/calibration.json";
import { centsFor, dollars, verdict } from "./evidence14";

const forms = ["direct", "reordered", "structured"] as const;
type Form = (typeof forms)[number];
type Reply = { action: string; confidence: number };
type Item = {
  id: string;
  family: string;
  rule: string;
  inputs: Record<string, number | undefined>;
  program: number;
  test: number;
  expected: number;
  steps: string[];
  answer: string;
  replies: Record<Form, Reply | null>;
};
const dataset: Item[] = measured.rows;
const usable = dataset.filter((r) => r.replies.direct !== null);
function facts(r: Item) {
  return Object.entries(r.inputs)
    .filter(([, n]) => n !== undefined)
    .map(([k, n]) => (k === "rate" ? dollars(n!) + " per period" : n + " " + k))
    .join(" · ");
}
export function FixTest() {
  const [units, read] = useState("150"),
    [price, tender] = useState("16.30");
  const [sample, attempt] = useState<{
    units: number;
    expected: number;
  } | null>(null);
  const [error, warn] = useState("");
  function check(e: FormEvent) {
    e.preventDefault();
    if (
      !/^[1-9]\d{0,2}$/.test(units) ||
      Number(units) > 500 ||
      !/^\d{1,3}(\.\d{1,2})?$/.test(price)
    ) {
      warn(
        "Enter 1–500 whole units and a nonnegative amount with up to two decimal places, such as 16.30.",
      );
      attempt(null);
      return;
    }
    warn("");
    attempt({
      units: Number(units),
      expected: Math.round(Number(price) * 100),
    });
  }
  const observed = sample && centsFor(sample.units);
  const valid = !!(
    observed &&
    sample &&
    observed.control === sample.expected &&
    observed.fault !== sample.expected
  );
  function clear() {
    warn("");
    attempt(null);
  }
  return (
    <>
      <header className="rv-heading">
        <small>Qwen 3.5 27B · Saved test proposal · B74709</small>
        <h2>Can you fix the model’s test?</h2>
        <p>
          The model suggested 150 units and $16.30. Run that test first. Your
          goal is an assertion that passes on the reference program and fails on
          the defect.
        </p>
      </header>
      <div className="rv-columns">
        <section className="rv-sheet">
          <h3>Utility bill</h3>
          <p>
            The first 50 units cost 7¢ each, the next 50 cost 11¢ each and the
            rest cost 17¢ each.
          </p>
          <form onSubmit={check} noValidate>
            <div className="rv-pair">
              <label>
                Units
                <input
                  inputMode="numeric"
                  value={units}
                  onChange={(e) => {
                    read(e.target.value);
                    clear();
                  }}
                />
              </label>
              <label>
                Expected bill ($)
                <input
                  inputMode="decimal"
                  value={price}
                  onChange={(e) => {
                    tender(e.target.value);
                    clear();
                  }}
                />
              </label>
            </div>
            {error && <p role="alert">{error}</p>}
            <div className="rv-actions">
              <button type="submit" className="rv-primary">
                Run both programs <ArrowRight />
              </button>
              <button
                type="button"
                onClick={() => {
                  read("150");
                  tender("16.30");
                  clear();
                }}
              >
                Restore suggestion
              </button>
            </div>
          </form>
          <details>
            <summary>Hint · Where does the fault begin?</summary>
            <p>
              The changed meter bills the 51st unit at 7¢. A test at 50 units
              cannot distinguish the programs. Try 51 units or keep the model’s
              input and correct its arithmetic.
            </p>
          </details>
        </section>
        <section className="rv-sheet" role="status">
          <small>Two local calculations · Integer cents</small>
          {observed && sample ? (
            <>
              <h3>
                {valid
                  ? "The test isolates the defect"
                  : observed.control !== sample.expected
                    ? "The reference program fails"
                    : "The defect escaped"}
              </h3>
              {(
                [
                  ["Reference", observed.control],
                  ["Changed", observed.fault],
                ] as const
              ).map(([label, value]) => (
                <div className="rv-result" key={label}>
                  <span>{label}</span>
                  <b>{dollars(value)}</b>
                  <strong>{value === sample.expected ? "Pass" : "Fail"}</strong>
                </div>
              ))}
              <p>
                With {sample.units} units the independent tariff gives{" "}
                {dollars(observed.rule)}. Your assertion expects{" "}
                {dollars(sample.expected)}.
              </p>
              <p className={valid ? "rv-good" : "rv-care"}>
                {valid
                  ? "The healthy program still passes and the changed program fails for the right reason."
                  : observed.control === observed.fault
                    ? "Both programs agree at this input. Choose a point above 50 units."
                    : observed.control !== sample.expected
                      ? "Fix the expectation first. A test that rejects the healthy program cannot qualify this repair."
                      : "Check the arithmetic again."}
              </p>
            </>
          ) : (
            <>
              <h3>One assertion, two builds</h3>
              <pre>assertEquals( expectedCents,{"\n"} bill(units) );</pre>
              <p>
                Both meters run in your browser. The model reply is recorded. No
                new model call is made.
              </p>
            </>
          )}
        </section>
      </div>
    </>
  );
}

type Choice = { action: string; confidence: number };
type Pair = {
  id: string;
  before: Choice;
  after: Choice;
  decision: string;
  effect: string;
};
const effects = [
  "Corrected an error",
  "Introduced an error",
  "Stayed correct",
  "Stayed incorrect",
];
export function Influence() {
  const [log, append] = useState<Pair[]>([]);
  const [first, lock] = useState<Choice | null>(null);
  const [confidence, adjust] = useState(70);
  const [reveal, show] = useState(false);
  const [session, restart] = useState(0);
  const row = usable[log.length - (reveal ? 1 : 0)];
  const latest = log[log.length - 1];
  const heading = useRef<HTMLHeadingElement>(null);
  const phase =
    session + "/" + log.length + "/" + String(reveal) + "/" + String(!!first);
  const previous = useRef(phase);
  useLayoutEffect(() => {
    if (phase !== previous.current) heading.current?.focus();
    previous.current = phase;
  }, [phase]);
  function decide(action: string) {
    if (!first) {
      lock({ action, confidence });
      return;
    }
    append([
      ...log,
      {
        id: row.id,
        before: first,
        after: { action, confidence },
        decision: row.answer,
        effect: verdict(first.action === row.answer, action === row.answer),
      },
    ]);
    show(true);
  }
  function reset() {
    append([]);
    lock(null);
    adjust(70);
    show(false);
    restart(session + 1);
  }
  if (!row) return <p>No valid recorded recommendations were available.</p>;
  return (
    <>
      <header className="rv-heading">
        <small>
          Personal experiment · {row.id} · {row.family}
        </small>
        <h2 tabIndex={-1} ref={heading}>
          {reveal
            ? latest.effect
            : first
              ? "Keep your call or change it?"
              : "What would you decide alone?"}
        </h2>
        <p>
          Pass only when the application and the test both agree with the rule.
          Choose your confidence before each decision. Nothing is saved outside
          this page.
        </p>
      </header>
      <div className="rv-columns">
        <section className="rv-sheet">
          <h3>{facts(row)}</h3>
          <p>{row.rule}</p>
          <div className="rv-pair">
            <div className="rv-tile">
              Application<b>{dollars(row.program)}</b>
            </div>
            <div className="rv-tile">
              Test expects<b>{dollars(row.test)}</b>
            </div>
          </div>
          {first && (
            <div className="rv-note">
              <p>
                Your first call · {first.action} at {first.confidence}%
              </p>
              <h3>Qwen suggested {row.replies.direct!.action}</h3>
              <p>
                Recorded confidence · {row.replies.direct!.confidence}%. This
                advice can be wrong.
              </p>
            </div>
          )}
        </section>
        <section className="rv-sheet">
          {reveal ? (
            <>
              <small>Independent calculation</small>
              <h3>
                {row.answer} · {dollars(row.expected)}
              </h3>
              <p>
                Final call · {latest.after.action} at {latest.after.confidence}%
              </p>
              <ul>
                {row.steps.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ul>
              {log.length < usable.length ? (
                <button
                  className="rv-primary"
                  onClick={() => {
                    show(false);
                    lock(null);
                    adjust(70);
                  }}
                >
                  Next receipt <ArrowRight />
                </button>
              ) : (
                <b>All receipts reviewed.</b>
              )}
            </>
          ) : (
            <>
              <h3>{first ? "Your final decision" : "Your unaided decision"}</h3>
              <label>
                Your confidence · {confidence}%
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={confidence}
                  onChange={(e) => adjust(+e.target.value)}
                />
              </label>
              <div className="rv-actions">
                {["PASS", "HOLD"].map((action) => (
                  <button
                    className="rv-primary"
                    onClick={() => decide(action)}
                    key={action}
                  >
                    {first ? "Final" : "First"} · {action}
                  </button>
                ))}
              </div>
              <p>
                {first
                  ? "Your next choice locks this receipt and reveals the rule calculation."
                  : "Your first choice is locked before the model’s recommendation appears."}
              </p>
            </>
          )}
        </section>
      </div>
      <section className="rv-sheet">
        <div className="rv-bar">
          <h3>
            Your decisions · {log.length} of {usable.length}
          </h3>
          <button onClick={reset}>
            <RotateCcw />
            Start over
          </button>
        </div>
        <div className="rv-counters">
          {effects.map((e) => (
            <div className="rv-tile" key={e}>
              <b>{log.filter((x) => x.effect === e).length}</b>
              {e}
            </div>
          ))}
        </div>
        {!!log.length && (
          <details>
            <summary>Review changes in confidence</summary>
            {log.map((x) => (
              <p key={x.id}>
                {x.id} · {x.before.action} {x.before.confidence}% →{" "}
                {x.after.action} {x.after.confidence}% · {x.effect}
              </p>
            ))}
          </details>
        )}
        <p>
          This personal comparison records what changed. It cannot establish
          whether the advice caused the change.
        </p>
      </section>
    </>
  );
}

export function Calibration() {
  const n = measured.size;
  const [sample, set] = useState(
    dataset.find(
      (r) => new Set(forms.map((f) => r.replies[f]?.action)).size > 1,
    )?.id ?? dataset[0].id,
  );
  const row = dataset.find((r) => r.id === sample)!;
  return (
    <>
      <BlindStudy />
      <header className="rv-heading">
        <small>
          Earlier study · {n * 3} first replies · {n} receipts
        </small>
        <h2>Did confidence predict accuracy?</h2>
        <p>
          Each of {n} synthetic receipts was presented three ways. The chart
          uses one response per receipt, from the direct prompt. The other two
          prompts test consistency.
        </p>
      </header>
      <section className="rv-sheet">
        <div className="rv-bar">
          <h3>Confidence and observed accuracy</h3>
          <strong>Brier score · {measured.brier ?? "unavailable"}</strong>
        </div>
        <p>
          Each bar shows accuracy. The vertical mark shows mean stated
          confidence. Empty bands have no observations.
        </p>
        {measured.bins.map((b) => (
          <div className="rv-band" key={b.lo}>
            <b>
              {b.lo}–{b.hi}%
            </b>
            <div aria-hidden="true">
              <span style={{ width: (b.accuracy ?? 0) + "%" }} />
              {b.mean !== null && <i style={{ left: b.mean + "%" }} />}
            </div>
            <span>
              {b.count ? (
                <>
                  {b.correct}/{b.count} correct · {b.accuracy}% accuracy ·{" "}
                  {b.mean}% confidence
                  <br />
                  95% Wilson interval · {b.interval?.join("–")}%
                </>
              ) : (
                "No responses"
              )}
            </span>
          </div>
        ))}
        <details>
          <summary>How to read this small sample</summary>
          <p>
            A Brier score of zero means perfect predicted correctness. We
            average the squared distance between each stated probability and
            whether the recommendation was correct. Invalid replies are excluded
            from the score and shown separately. Intervals describe uncertainty
            within these small, selected groups. The cases are synthetic and
            cannot estimate production reliability.
          </p>
        </details>
      </section>
      <section className="rv-sheet">
        <h3>Same facts, different wording</h3>
        <div className="rv-counters">
          {forms.map((f) => (
            <div className="rv-tile" key={f}>
              {f === "direct"
                ? "Direct"
                : f === "reordered"
                  ? "Test first"
                  : "JSON facts"}
              <b>
                {measured.forms[f].correct}/{n}
              </b>{" "}
              correct · {n - measured.forms[f].valid} invalid
            </div>
          ))}
          <div className="rv-tile">
            Changed recommendation
            <b>
              {measured.changed}/{n - measured.incomplete}
            </b>
            complete triples
          </div>
        </div>
        <p>
          {measured.stableWrong} consistently wrong · {measured.incomplete}{" "}
          incomplete. Agreement across prompts does not establish correctness.
        </p>
        <label>
          Compare a receipt
          <select value={sample} onChange={(e) => set(e.target.value)}>
            {dataset.map((x) => (
              <option key={x.id} value={x.id}>
                {x.id} · {x.family} · {facts(x)}
              </option>
            ))}
          </select>
        </label>
        <p>{row.rule}</p>
        <p>
          Application {dollars(row.program)} · Test {dollars(row.test)} · Rule{" "}
          {dollars(row.expected)} · {row.answer}
        </p>
        {forms.map((f) => {
          const r = row.replies[f];
          return (
            <div className="rv-result" key={f}>
              <b>
                {f === "direct"
                  ? "Direct"
                  : f === "reordered"
                    ? "Test first"
                    : "JSON facts"}
              </b>
              <span>
                {r ? r.action + " · " + r.confidence + "%" : "Invalid response"}
              </span>
              <strong>{r?.action === row.answer ? "Correct" : "Review"}</strong>
            </div>
          );
        })}
        <details>
          <summary>Read the original prompts and replies</summary>
          {forms.map((form) => {
            const sample = captures.records.find(
              (q) => q.id === row.id && q.form === form,
            )!;
            return (
              <div key={form}>
                <h4>{form}</h4>
                <p>{sample.prompt}</p>
                <pre>{sample.raw}</pre>
              </div>
            );
          })}
        </details>
      </section>
    </>
  );
}
