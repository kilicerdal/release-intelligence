"use client";

import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  GitCommitHorizontal,
  FlaskConical,
  FileCheck2,
  Scale,
  Terminal,
  Database,
} from "lucide-react";
import receipt from "../../evaluation/v12.11/rebate.json";

const runs = [receipt.runs[1], receipt.runs[3], receipt.runs[4]];
const options = ["Original tests", "Add the assertion", "Repair the code"];
const steps = [
  ["Change", "Git", GitCommitHorizontal],
  ["Execute", "Maven · JUnit", FlaskConical],
  ["Validate", "Python · XML", FileCheck2],
  ["Decide", "CLI", Scale],
] as const;
const titles = [
  "What changed in the calculation?",
  "Which checks actually ran?",
  "Does the report cover the promise?",
  "What can the reviewer conclude?",
];
export function Trace({
  offline = false,
  query = "",
}: {
  offline?: boolean;
  query?: string;
}) {
  const [index, select] = useState(0);
  const [step, move] = useState(0);
  const run = runs[index];
  const result = run.diagnostic!;
  const missing = run.boundary === "missing";
  const fixed = run.boundary === "passed";
  const mark = missing ? "Missing" : fixed ? "Passed" : "Failed";
  const recommendation = missing
    ? "Hold for the missing tie case"
    : fixed
      ? "Review the repair and verify who ran it"
      : "Block the underpayment";
  const stages = [
    run.revision.slice(0, 8),
    `${run.passed}/${run.passed + run.failed} passed`,
    mark,
    result.exitCode === 1 ? result.decision : "Checks passed",
  ];
  const test = run.assertion;
  const takeaways = [
    fixed
      ? "Rounding half up restores the customer’s cent. Compare this with the broken revision using exactly the same expanded suite."
      : "Half-even rounding pays 10¢ at a 10.5¢ tie. The written rule requires 11¢. The same revision appears in the first two comparisons.",
    missing
      ? "The original tests cover $1.04 and $1.06. Neither reaches a half-cent tie."
      : "The same test code runs on the original implementation, the proposed change and the repair. Only the proposal fails.",
    "The CLI validates the JUnit report and maps the test name to the rule. A passing result alone cannot show whether the method checked the amount.",
    fixed
      ? "The mapped checks pass. The importer cannot establish who ran them. Release authority stays with the reviewer."
      : missing
        ? "The reviewer can hold the release and ask for the missing test. The CLI returns BLOCK because the report has no result for the required tie case."
        : "The independent assertion now proves a one-cent underpayment. Keep the test and change the calculation.",
  ];
  const target = offline
    ? "#rebate-" + run.id
    : "/regression" + query + "#rebate-" + run.id;
  return (
    <main className="trace144" data-exercise="system-trace" tabIndex={-1}>
      <a className="tr-link" href={offline ? "#home" : "/challenge" + query}>
        <ArrowLeft size={17} />
        {offline ? "All cases" : "Release workshop"}
      </a>
      <header className="tr-head">
        <div>
          <small>Architecture · REBATE-7</small>
          <h1>From one line to a release decision</h1>
          <p>
            Follow a $1.05 purchase through four components. Switch builds to
            see which evidence changes the decision.
          </p>
        </div>
      </header>
      <div
        className="tr-tabs"
        role="group"
        aria-label="Choose a recorded build"
      >
        {options.map((text, i) => (
          <button
            key={text}
            type="button"
            aria-pressed={index === i}
            onClick={() => select(i)}
          >
            {text}
          </button>
        ))}
      </div>
      <div className="tr-track" role="group" aria-label="Follow the evidence">
        {steps.map(([name, tech, Icon], i) => (
          <button
            key={name}
            type="button"
            aria-current={step === i ? "step" : undefined}
            aria-controls="trace-detail"
            onClick={() => move(i)}
          >
            <span>
              <Icon size={21} aria-hidden="true" /> {i + 1} · {name}
            </span>
            <small>
              {tech}
              {i === 3 && ` · exit ${result.exitCode}`}
            </small>
            <b>{stages[i]}</b>
            {i < 3 && (
              <ArrowRight aria-hidden="true" className="tr-arrow" size={18} />
            )}
          </button>
        ))}
      </div>
      <p className="tr-status" role="status" aria-atomic="true">
        {options[index]}. Step {step + 1} of 4. {titles[step]} {stages[step]}.
        CLI · {result.decision}. Reviewer · {recommendation}.
      </p>
      <section
        id="trace-detail"
        className="tr-detail"
        aria-label={titles[step]}
      >
        <div>
          <small>
            {steps[step][1]} · Step {step + 1} of 4
          </small>
          <h2>{titles[step]}</h2>
          <p>{takeaways[step]}</p>
          <div className="tr-buttons">
            {step > 0 && (
              <button type="button" onClick={() => move(step - 1)}>
                Previous
              </button>
            )}
            {step < 3 ? (
              <button type="button" onClick={() => move(step + 1)}>
                Next · {steps[step + 1][0]} <ArrowRight size={16} />
              </button>
            ) : (
              <a href={target}>
                Inspect this build <ArrowRight size={16} />
              </a>
            )}
          </div>
        </div>
        <div className="tr-record">
          <small>
            <Terminal size={16} /> Recorded evidence · {run.id}
          </small>
          {step === 0 ? (
            <>
              <b>Rebate.java · line {receipt.line}</b>
              <code>
                {run.statement
                  .replace(".setScale", "\n  .setScale")
                  .replace(".intValueExact", "\n  .intValueExact")}
              </code>
              <span>Git · {run.revision.slice(0, 12)}</span>
            </>
          ) : step === 1 ? (
            <>
              <b>
                {run.passed} passed · {run.failed} failed
              </b>
              {Object.entries(run.tests).map(([key, status]) => (
                <span key={key}>
                  {key.split("::")[1]} · {status}
                </span>
              ))}
              <code>Maven exit {run.mavenExit}</code>
            </>
          ) : step === 2 ? (
            <>
              <b>
                {receipt.requirement} · {mark}
              </b>
              <code>{receipt.test}</code>
              <span>
                {test
                  ? `Expected ${test.expected}¢ · observed ${test.actual}¢`
                  : "No result for the required assertion"}
              </span>
              <span>Test source · {run.testSourceSha256.slice(0, 12)}</span>
            </>
          ) : (
            <>
              <b>{result.decision}</b>
              <code>ri annotate … --enforce · exit {result.exitCode}</code>
              <span>{result.blockers[0] ?? result.evidence}</span>
            </>
          )}
        </div>
      </section>
      <div className="tr-recommendation">
        <div>
          <small>Reviewer’s call</small>
          <strong>{recommendation}</strong>
        </div>
        <a
          href={
            (offline ? "" : "/challenge" + query) +
            (missing ? "#evidence-build" : "#evidence-assertion")
          }
        >
          {missing
            ? "Why hold a green build?"
            : "Compare the test with and without its assertion"}
          <ArrowRight size={16} aria-hidden="true" />
        </a>
      </div>
      <details>
        <summary>What runs locally, and what is recorded?</summary>
        <p>
          These are saved results from synthetic Git repositories and clean
          Maven builds. This page only reads the saved evidence. In the Java
          replay, the Python CLI compares each JUnit report with the written
          policy. This path needs neither a database nor an AI model.
        </p>
        <code>.venv/bin/python -m scripts.regression129 --verify</code>
        <p>
          <Database size={16} /> The live refund exercise takes a different
          path. The Next.js dashboard calls FastAPI, which opens separate
          PostgreSQL sessions. A separate observer checks the lock wait and
          final journal. The offline edition reads the captured observations.
        </p>
        <a
          className="tr-link"
          href={offline ? "#race" : "/challenge" + query + "#race"}
        >
          Race the refunds <ArrowRight size={17} />
        </a>
      </details>
    </main>
  );
}
