"use client";

import { useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import evaluation from "./evidence.json";
import studyData from "../../evaluation/v14.3/report.json";
import prompts from "../../evaluation/v14.3/prompts.json";
import BlindChallenge from "./BlindChallenge";

const { rain, paired } = evaluation;
type Probe = keyof typeof rain.probes;
const probes = Object.keys(rain.probes) as Probe[];
const split = rain.cases.findIndex((edit) => edit.split);
const tabs = [
  "Compare assistants",
  "Confidence",
  "Failure types",
  "Blind challenge",
];

function Comparison() {
  const [index, choose] = useState(split);
  const [probe, inspect] = useState<Probe>("C");
  const current = rain.cases[index];
  const expected = rain.expected[probe];
  const actual = current.results[probe];
  const exposes = current.accepted.includes(probe);

  return (
    <>
      <h2>Did the code change the result?</h2>
      <p>
        Each assistant reviewed eight edits to a rainfall counter. On edit 7,
        Qwen 27B flagged probe C. ChatGPT, Copilot, Claude and Codex chose SAFE.
        Check the six recorded tests yourself.
      </p>
      <div className="ai-choice" role="group" aria-label="Choose an edit">
        {rain.cases.map((edit, n) => (
          <button
            key={edit.id}
            aria-pressed={index === n}
            onClick={() => {
              choose(n);
              inspect(probes.find((p) => edit.accepted.includes(p)) ?? "C");
            }}
          >
            {edit.id}
            {edit.split && " · Split"}
          </button>
        ))}
      </div>
      <div className="ai-columns">
        <article aria-label="Executed probe">
          <small>
            Edit {current.id} ·{" "}
            {current.split ? "Different answers" : "Valid replies agree"}
          </small>
          <h3>{current.edit}</h3>
          <label>
            Inspect probe
            <select
              value={probe}
              onChange={(e) => inspect(e.target.value as Probe)}
            >
              {probes.map((probe) => (
                <option key={probe}>{probe}</option>
              ))}
            </select>
          </label>
          <code>{JSON.stringify(rain.probes[probe])}</code>
          <div className="ai-pair">
            <span>
              Required
              <br />
              Total · count<b>{expected.join(" · ")}</b>
            </span>
            <span>
              Recorded
              <br />
              Total · count<b>{actual.join(" · ")}</b>
            </span>
          </div>
          <p role="status">
            Probe {probe}{" "}
            {exposes
              ? "exposes a difference."
              : "gives the required total and count."}{" "}
            Accepted answer · <strong>{current.accepted.join(" or ")}</strong>.
          </p>
          {index === split && (
            <p>
              Adding one to every event ID preserves equality. In probe C the
              two gauges are different, so both readings still count. All six
              outputs match. The 27B model’s C is a false alarm.
            </p>
          )}
          <details>
            <summary>Read the rule and probe format</summary>
            <p>
              {rain.rule} SAFE means none of the six probes exposed a
              difference.
            </p>
          </details>
        </article>
        <div>
          <table>
            <caption>First replies · Edit {current.id}</caption>
            <thead>
              <tr>
                <th>Assistant</th>
                <th>Pick</th>
                <th>Batch</th>
              </tr>
            </thead>
            <tbody>
              {rain.participants.map((person) => {
                const answer = person.answers[index];
                return (
                  <tr key={person.name}>
                    <th scope="row">
                      {person.name}
                      <span>
                        {person.cohort}
                        {person.cohort === "Initial"
                          ? " · " + person.channel
                          : person.channel.includes("Medium")
                            ? " · Medium"
                            : ""}
                      </span>
                    </th>
                    <td>
                      <strong
                        className={
                          answer && current.accepted.includes(answer)
                            ? ""
                            : "ai-warn"
                        }
                      >
                        {answer ?? "Invalid"}
                      </strong>
                    </td>
                    <td>
                      {person.score}/{rain.cases.length}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="ai-note">
            The 3B reply included Markdown. The registered format rule rejected
            the whole batch. We exclude it from vote comparisons.
          </p>
        </div>
      </div>
      <p>
        These synthetic edits test a narrow skill. Hosted labels came from the
        interfaces. The sessions and collection times differ, and replies
        contain no reasoning. Only the observable differences are explained
        here.
      </p>
    </>
  );
}

const all = studyData.rows;
const families = [...new Set(prompts.map((p) => p.family))];
const methods = [
  ["agreement", "Agreement"],
  ["qwen", "Qwen 3.5 27B"],
  ["control", "Rule check"],
] as const;
type Sample = typeof all;

function Calibration({ study }: { study: string }) {
  const [family, setFamily] = useState("");
  const rows = all.filter((_, i) => !family || prompts[i].family === family);
  const bands = [...new Set(rows.map((r) => r.confidence))].sort(
    (a, b) => a - b,
  );
  const correct = (r: Sample[number]) => r.answer === r.qwen;
  const gain = rows.filter((r) => correct(r) && r.agreement !== r.answer);
  const loss = rows.filter((r) => !correct(r) && r.agreement === r.answer);
  const error =
    rows.reduce(
      (sum, r) => sum + (r.confidence / 100 - Number(correct(r))) ** 2,
      0,
    ) / rows.length;
  return (
    <>
      <h2>How reliable was 100% confidence?</h2>
      <p>
        Local Qwen 3.5 27B reviewed 120 fresh synthetic receipts, one prompt
        each. A correct approval requires both the program and its test to agree
        with the charge specified by the rule.
      </p>
      <label>
        Billing rule{" "}
        <select value={family} onChange={(e) => setFamily(e.target.value)}>
          <option value="">All rules</option>
          {families.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <div className="ai-columns">
        <article aria-label="Confidence calibration">
          <small>Stated confidence vs observed accuracy</small>
          {bands.map((conf) => {
            const batch = rows.filter((r) => r.confidence === conf);
            const hits = batch.filter(correct).length;
            const percent = (100 * hits) / batch.length;
            return (
              <div key={conf} className="ai-bar">
                <b>{conf}% confidence</b>
                <div aria-hidden="true">
                  <span style={{ width: percent + "%" }} />
                  <i style={{ left: conf + "%" }} />
                </div>
                <span>
                  {hits}/{batch.length} correct · {percent.toFixed(1)}% accuracy
                </span>
              </div>
            );
          })}
          <p>
            The line marks the claim. The bar shows actual accuracy. Only
            observed confidence values appear.
          </p>
          <p>
            <strong>Brier score · {error.toFixed(4)}</strong>
            <br />
            Mean squared error between stated probability and actual
            correctness. Zero is best.
          </p>
        </article>
        <div>
          <table>
            <caption>Same {rows.length} receipts</caption>
            <thead>
              <tr>
                <th>Method</th>
                <th>Correct</th>
                <th>Unsafe passes</th>
              </tr>
            </thead>
            <tbody>
              {methods.map(([key, label]) => (
                <tr key={key}>
                  <th scope="row">{label}</th>
                  <td>{rows.filter((r) => r.answer === r[key]).length}</td>
                  <td>
                    {
                      rows.filter(
                        (r) => r.answer === "HOLD" && r[key] === "PASS",
                      ).length
                    }
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p role="status">
            <strong>
              Qwen vs agreement · {gain.length} gains, {loss.length} losses.
            </strong>{" "}
            {gain.length
              ? "Qwen flagged two parking defects that agreement missed."
              : "No additional defects caught here."}
          </p>
          {gain.length > 0 && (
            <details>
              <summary>Inspect the two gains</summary>
              <p>
                The first 15 minutes are free. Even a partial period after that
                incurs the full rate.
              </p>
              {gain.map((row) => {
                const card = prompts.find((c) => c.id === row.id)!;
                return (
                  <p key={row.id}>
                    <b>
                      {row.id} · {card.inputs.minutes} minutes
                    </b>
                    <br />
                    Program {card.program}¢ · Test {card.test}¢ · Required{" "}
                    {row.expected}¢<br />
                    Qwen {row.qwen} at {row.confidence}% · Agreement{" "}
                    {row.agreement} · Rule {row.control}
                  </p>
                );
              })}
            </details>
          )}
          <p>
            Agreement checks whether the two amounts match. The rule check
            calculates a charge separately and helped create the examples. Its
            score is a control on this sample.
          </p>
          <a href={study}>
            Inspect the receipts <ArrowRight size={16} />
          </a>
        </div>
      </div>
    </>
  );
}

const categories = [
  [
    "missing",
    "Missing evidence",
    "The summary omitted the assertion field. A matching charge alone could not support an approval.",
  ],
  [
    "unsupported",
    "Unsupported approval",
    "The model treated the receipt as supported despite an explicit false assertion flag.",
  ],
  [
    "arithmetic",
    "Incorrect amount",
    "The model’s calculated charge differed from the independent calculation.",
  ],
] as const;
const confident = all.filter(
  (r) => r.confidence === 100 && r.qwen !== r.answer,
);

function Failures() {
  return (
    <>
      <h2>Where did the review break down?</h2>
      <p>
        Open a category to inspect a recorded example. Counts can overlap. The
        first three use {paired.n} Qwen 3.5 27B replies on 36 synthetic receipts
        under two prompts and two evidence levels.
      </p>
      {categories.map(([name, label, note]) => {
        const row = paired[name];
        return (
          <details key={name} className="ai-category">
            <summary>
              {label} · {row.count}/{paired.n}
            </summary>
            <p>{note}</p>
            <p>
              <b>
                {row.id} · {row.arm}
              </b>
              <br />
              Assertion · {String(row.asserted ?? "omitted")}
              <br />
              Calculated {row.calculated}¢ · required {row.expected}¢<br />
              Model {row.action} · required {row.target} · guard {row.guard}
            </p>
          </details>
        );
      })}
      <details className="ai-category">
        <summary>
          Overconfidence · {confident.length}/
          {all.filter((r) => r.confidence === 100).length} replies at 100%
        </summary>
        <p>
          Separate blind study · {all.length} receipts. These were wrong
          decisions at exactly 100% stated confidence. Each approved a matching
          defect.
        </p>
        <p>
          <b>
            {confident[0].id} · {confident[0].qwen} at 100%
          </b>
          <br />
          {confident[0].steps.join(" ")} Required {confident[0].answer}.
        </p>
      </details>
    </>
  );
}

export default function Evaluation({
  home = "#home",
  study = "#model-study",
}: { home?: string; study?: string } = {}) {
  const [tab, select] = useState(0);
  return (
    <main
      aria-labelledby="models-heading"
      className="ai153"
      tabIndex={-1}
      data-exercise="ai-evaluation"
    >
      <a href={home}>
        <ArrowLeft size={16} /> Back to cases
      </a>
      <header>
        <small>AI evaluation · Recorded first replies</small>
        <h1 id="models-heading">When should we question AI?</h1>
      </header>
      <div className="ai-tabs" role="group" aria-label="AI evaluation views">
        {tabs.map((label, i) => (
          <button
            key={label}
            aria-pressed={tab === i}
            onClick={() => select(i)}
          >
            {label}
          </button>
        ))}
      </div>
      <section aria-label={tabs[tab]}>
        {tab === 0 ? (
          <Comparison />
        ) : tab === 1 ? (
          <Calibration study={study} />
        ) : tab === 2 ? (
          <Failures />
        ) : (
          <BlindChallenge />
        )}
      </section>
    </main>
  );
}
