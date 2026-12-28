"use client";

import { useState } from "react";
import report from "../../evaluation/v8.4/blind/report.json";
import sheet from "../../evaluation/v8.4/blind/answers.json";
import prompts from "../../evaluation/v8.4/blind/prompts.json";
import small from "../../evaluation/v8.4/blind/local-1.json";
import large from "../../evaluation/v8.4/blind/local-2.json";
import s from "./judgment.module.css";

const recordings = [small, large];

export function Holdout() {
  const [model, choose] = useState(1);
  const [version, select] = useState(2);
  const [caseId, inspect] = useState("T38520");
  const panel = report.panels[model];
  const group = panel.groups[version];
  const cases = sheet.answers
    .map((row, index) => ({ ...row, index }))
    .filter((row) => row.version === group.version);
  const current = cases.find((row) => row.answer.cite === caseId) ?? cases[0];
  const observation = JSON.parse(prompts[current.index].split("\n").pop()!) as {
    observed: number;
    asserted: boolean;
  };
  const result = panel.actions[current.index];
  const exact = panel.exact[current.index];
  const recording = recordings[model].replies[current.index];

  return (
    <section id="holdout" aria-labelledby="holdoutTitle">
      <small>05 / Held-out decisions</small>
      <h2 id="holdoutTitle">A correct calculation, a wrong approval</h2>
      <p>
        Qwen 27B calculated 881 cents for the first share of a $52.81 pool split
        six ways. It approved a receipt showing 880 cents. Inspect T38520 or
        choose another of the 54 cases across six financial rules. Both local
        models saw the same test receipts without the answer key or version
        labels. These three fictional releases use different samples. Scores
        describe those samples only.
      </p>
      <div className={s.buttons}>
        <label>
          Holdout model
          <select
            value={model}
            onChange={(e) => choose(Number(e.target.value))}
          >
            <option value={0}>Qwen 2.5 Coder 3B</option>
            <option value={1}>Qwen 3.5 27B</option>
          </select>
        </label>
        <button
          type="button"
          className={s.secondary}
          onClick={() => {
            choose(1);
            select(2);
            inspect("T38520");
          }}
        >
          Show T38520
        </button>
      </div>
      <div className={s.metrics}>
        {panel.groups.map((g, index) => (
          <button
            type="button"
            key={g.version}
            className={s.metric}
            aria-pressed={version === index}
            onClick={() => {
              select(index);
              inspect("");
            }}
          >
            <span>{g.version}</span>
            <strong>
              {g.exact} / {g.n} <span>exact</span>
            </strong>
            <span>
              {g.invalid} invalid · {g.abstentions} abstained
            </span>
          </button>
        ))}
      </div>
      <div className={s.split}>
        <div>
          <h3>Release decisions</h3>
          <table className={s.receipt}>
            <caption>Recommendation errors for {group.version}</caption>
            <thead>
              <tr>
                <th scope="col">Error</th>
                <th scope="col">Count</th>
                <th scope="col">Cases</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">False approval</th>
                <td>{group.falseApprovals}</td>
                <td>{group.nonPassing} nonpassing</td>
              </tr>
              <tr>
                <th scope="row">False rejection</th>
                <td>{group.falseRejections}</td>
                <td>{group.passing} passing</td>
              </tr>
              <tr>
                <th scope="row">Escaped defect</th>
                <td>{group.escapedDefects}</td>
                <td>{group.defective} defective</td>
              </tr>
            </tbody>
          </table>
          {group.invalid === group.n && (
            <p className={s.warning}>
              No valid decisions. Zero counted errors cannot establish safety.
            </p>
          )}
          <p>
            PASS on a defect or missing assertion is a false approval. Only the
            first is an escape. HOLD on a passing test is a false rejection.
            Invalid replies remain in every applicable denominator.
          </p>
        </div>
        <div>
          <label>
            Inspect a receipt
            <select
              value={current.answer.cite}
              onChange={(e) => inspect(e.target.value)}
            >
              {cases.map((row) => (
                <option key={row.answer.cite} value={row.answer.cite}>
                  {row.answer.cite} · {row.family} ·{" "}
                  {panel.exact[row.index]
                    ? "Exact"
                    : panel.actions[row.index]
                      ? "Mismatch"
                      : "Invalid"}
                </option>
              ))}
            </select>
          </label>
          <div className={exact ? s.ok : s.warning} role="status">
            <strong>
              {result ?? "Invalid reply"} · Required {current.answer.action}
            </strong>
            <div>
              Observed {observation.observed} cents · Expected{" "}
              {current.answer.expected} cents
            </div>
            <div>
              {observation.asserted ? "Asserted" : "Assertion missing"} ·{" "}
              {exact ? "All three fields match" : "Check the reply"}
            </div>
          </div>
          <details>
            <summary>Original prompt and first response</summary>
            <pre>{prompts[current.index]}</pre>
            <pre>{recording.response || "No response recorded"}</pre>
            <p>Stop reason · {recording.reason}</p>
          </details>
        </div>
      </div>
      <details className={s.proof}>
        <summary>How to reproduce the holdout</summary>
        <p>
          Each exact answer needs the correct decision, receipt ID and expected
          cents. The collector recorded the design before drawing cases and
          recorded hashes of both inputs and answers before sending the first
          prompt. The operator could read the key. No outside reviewer attested
          to its secrecy.
        </p>
        <pre>.venv/bin/python -m assurance.blind verify</pre>
        <code>{report.seal}</code>
      </details>
    </section>
  );
}
