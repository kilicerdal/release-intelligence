"use client";
import { Top, useRunQuery, usePageTitle } from "../release";
import { useState } from "react";
import { ChevronDown, Check, TriangleAlert, Download } from "lucide-react";
import metrics from "../../evaluation/v1/metrics.json";
import predictions from "../../evaluation/v1/predictions.json";
import labels from "../../evaluation/v1/labels.json";
import inputs from "../../evaluation/v1/inputs.json";
import study from "../../evaluation/holdout/metrics.json";
import oracle from "../../evaluation/holdout/oracle.json";
import blind from "../../evaluation/holdout/predictions.json";
const scores = [
  ["Risks detected", metrics.risks_caught],
  ["Safe cases cleared", metrics.safe_correct],
  ["Correct abstentions", metrics.insufficient_correct],
  ["Failure classifications", metrics.classification],
] as const;
const known = labels as Record<
  string,
  {
    scenario: string;
    category: string | null;
    verdict: string;
    test: string | null;
  }
>;
function exportData() {
  const url = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          {
            inputs,
            labels,
            predictions,
            metrics,
            holdout: { study, oracle, blind },
          },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    ),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "release-intelligence-v1.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export default function Evaluation() {
  return (
    <>
      <Top queue backLabel="Dashboard" />
      <Results />
    </>
  );
}
function Results() {
  usePageTitle("Original evaluation");
  const query = useRunQuery();
  const [scope, filter] = useState("All cases");
  const entries = predictions.predictions.filter(
    (r) =>
      scope === "All cases" ||
      (scope === "AI trials"
        ? known[r.id].test
        : metrics.disagreements.includes(r.id)),
  );
  return (
    <main className="evaluation">
      <div className="flex justify-between items-center mb-7">
        <small>Evaluation lab · v1 · {metrics.cases} synthetic cases</small>
        <button className="outlineBtn" onClick={exportData}>
          <Download />
          Dataset & results
        </button>
      </div>
      <h1>How reliable is the assessment?</h1>
      <p>
        These fixtures test the release rules and failure signatures. Model
        suggestions are evaluated separately. They cannot change the release
        decision.
      </p>
      <a className="my-4" href={"/lab" + query + "#study"}>
        Open the 28-case AI study →
      </a>
      <div className="scores">
        {scores.map(([title, [n, max]]) => (
          <section key={title}>
            <p>{title}</p>
            <h2>
              {n} <span>/ {max}</span>
            </h2>
            <meter aria-label={title} value={n} max={max} />
          </section>
        ))}
      </div>
      <section className="detail">
        <h3>Choosing the next test</h3>
        <p>
          Rules ranked the intended requirement first on{" "}
          {metrics.rules_first_priority.join(" of ")} green builds with a gap.
          Each local model also had to select a test, explanation and code
          citation. Only validated recommendations could reach the reviewer.
        </p>
        {Object.entries(metrics.models).map(([name, m]) => (
          <div className="modelScore" key={name}>
            <b>{name}</b>
            <div className="scale" aria-hidden>
              {Array.from({ length: m.attempted }, (_, i) => (
                <i key={i} className={i < m.accepted_correct ? "ok" : ""} />
              ))}
            </div>
            <b>
              {m.accepted_correct}/{m.attempted} accepted
            </b>
            <span>{m.mean_seconds.toFixed(2)} s avg</span>
          </div>
        ))}
        <p>
          The validator rejected{" "}
          {Object.values(metrics.models).reduce(
            (s, m) => s + m.rejected.length,
            0,
          )}{" "}
          suggestions. No accepted choice disagreed with its test label. Local
          API fees were $0. The rule engine averaged{" "}
          {metrics.rule_ms_mean.toFixed(3)} ms per fixture, excluding collection
          and storage.
        </p>
        <div className="explain">
          <TriangleAlert />
          <p>
            These are authored Northstar-style examples, including reworded
            cases. Labels were read after prediction. No independent reviewer
            has validated them. Results do not establish an AI improvement on
            unseen repositories.
          </p>
        </div>
      </section>
      <section className="detail mt-5">
        <small>Executable follow-up · {study.n} candidates</small>
        <h2>What did the extra review catch?</h2>
        <p>
          Each candidate changes a posting rule. We saved predictions, then ran
          additional checks on the same implementation to establish whether it
          was defective.
        </p>
        {(
          [
            ["CI failures", study.ci_detected],
            ["Rules flagged", study.rules_flagged],
            ["Safe but flagged", study.safe_flagged],
          ] as const
        ).map(([label, n], index) => (
          <div className="modelScore" key={label}>
            <b>{label}</b>
            <div className="scale">
              {Array.from({ length: 15 }, (_, i) => (
                <i
                  key={i}
                  className={i < n ? (index === 2 ? "gap" : "ok") : ""}
                />
              ))}
            </div>
            <b>{n} / 15</b>
            <span>{index === 2 ? "safe" : "defective"}</span>
          </div>
        ))}
        <p>
          Candidate 4 rejected a payment equal to the full balance. The ordinary
          debit test passed with a smaller amount. Both CI and the assessment
          missed that boundary.
        </p>
        <div className="explain">
          <TriangleAlert />
          <p>
            On {study.trials} green candidates with gaps, rules and Qwen Coder
            each selected a defect-revealing first test{" "}
            {study.first_test_detected.next} times. The exercise did not show an
            AI advantage. These are variations of one synthetic workflow.
          </p>
        </div>
      </section>
      <section className="cases">
        <div className="head">
          <h3>Case explorer · {entries.length}</h3>
          <select
            value={scope}
            aria-label="Case filter"
            onChange={(e) => filter(e.target.value)}
          >
            {["All cases", "Classification misses", "AI trials"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        {entries.map((r) => {
          const label = known[r.id],
            miss = metrics.disagreements.includes(r.id);
          return (
            <details key={r.id}>
              <summary>
                {miss ? <TriangleAlert /> : <Check className="good" />}
                <code>{r.id}</code>
                <b>{label.scenario}</b>
                <span>{r.status}</span>
                <ChevronDown />
              </summary>
              <div>
                <p>
                  Expected {label.verdict} · Observed {r.status}
                </p>
                {label.category && (
                  <p>
                    Expected cause · {label.category}　Observed · {r.category}
                  </p>
                )}
                {label.test && <p>Expected test · {label.test}</p>}
                <pre>
                  {JSON.stringify(
                    {
                      input: inputs.find((i) => i.id === r.id)?.snapshot,
                      output: r,
                    },
                    null,
                    2,
                  )}
                </pre>
              </div>
            </details>
          );
        })}
      </section>
    </main>
  );
}
