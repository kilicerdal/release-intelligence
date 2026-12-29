"use client";

import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Download,
  FileCheck2,
  GitPullRequest,
  Scale,
  Terminal,
} from "lucide-react";
import { case14 } from "../challenge/evidence14";
import { ProjectLink } from "../challenge/Attribution";
import study from "../../evaluation/v14.3/report.json";

const { runs, strength, proof } = case14;
const samples = [
  ["Original tests", runs[1], "Hold for the missing test"],
  ["Add assertion", runs[3], "Block the underpayment"],
  ["Repair code", runs[4], "Review the repair"],
] as const;
const { sweep } = strength;
const sharedErrors = study.rows.filter((row) => row.arm === "shared");
const approvals = sharedErrors.filter((row) => row.qwen === "PASS").length;
const caught = sharedErrors.filter((row) => row.control === "HOLD").length;

export function Portfolio({
  offline = false,
  pdf,
}: {
  offline?: boolean;
  pdf: string;
}) {
  const [index, choose] = useState(0);
  const [, sample, verdict] = samples[index];
  const assertion = sample.assertion;
  const missing = sample.boundary === "missing";
  const repaired = sample.boundary === "passed";

  return (
    <main
      className="pf"
      data-exercise="portfolio"
      aria-labelledby="pf-title"
      tabIndex={-1}
    >
      <div className="pf-top">
        <a href={offline ? "#home" : "/challenge"}>
          <ArrowLeft size={16} aria-hidden="true" />
          {offline ? "All cases" : "Release workshop"}
        </a>
        <ProjectLink />
      </div>
      <div className="pf-intro">
        <div className="pf-label">Erdal Kilic · Independent SDET project</div>
        <h1 id="pf-title">How I decide what a release can claim</h1>
        <p>
          A green build left one price untested. I built Release Intelligence to
          trace a change to a customer promise and check whether an assertion
          could catch a one-cent error.
        </p>
        <a
          className="pf-handout"
          href={"data:application/pdf;base64," + pdf}
          download="Erdal-Kilic-Engineering-Portfolio.pdf"
        >
          <Download size={17} aria-hidden="true" />
          Download portfolio PDF
        </a>
      </div>
      <section className="pf-board" aria-labelledby="pf-diagram">
        <div className="pf-label">
          Release architecture · Synthetic Java case
        </div>
        <h2 id="pf-diagram">One purchase, three builds</h2>
        <p>A 10% rebate on $1.05 is 10.5¢. The rule says to round up to 11¢.</p>
        <div
          role="group"
          aria-label="Compare recorded builds"
          className="pf-tabs"
        >
          {samples.map(([title], i) => (
            <button
              key={title}
              type="button"
              aria-pressed={i === index}
              onClick={() => choose(i)}
            >
              {title}
            </button>
          ))}
        </div>
        <div className="pf-flow" aria-live="polite" aria-atomic="true">
          <div className="pf-inputs">
            <div>
              <b>
                <GitPullRequest aria-hidden="true" size={17} /> Git + policy
              </b>
              <strong>Revision {sample.revision.slice(0, 8)}</strong>
              <span>REBATE-7 requires {proof.expected}¢ on $1.05</span>
            </div>
            <div>
              <b>
                <FileCheck2 aria-hidden="true" size={17} /> Maven + JUnit
              </b>
              <strong>
                {sample.passed} passed · {sample.failed} failed
              </strong>
              <span>
                {assertion
                  ? "Observed " + assertion.actual + "¢ on $1.05"
                  : "No test at $1.05"}
              </span>
            </div>
          </div>
          <div className="pf-gate">
            <b>
              <Terminal size={17} aria-hidden="true" /> Python CLI
            </b>
            <strong className="pf-outcome" data-ready={repaired}>
              {sample.decision}
            </strong>
            <span>
              {missing
                ? "Required test missing"
                : repaired
                  ? "Required test passed"
                  : "Required test failed"}
            </span>
          </div>
          <div className="pf-human">
            <b>
              <Scale size={17} aria-hidden="true" /> Reviewer
            </b>
            <strong>{verdict}</strong>
            <span>
              {missing
                ? "Add a half-cent tie."
                : repaired
                  ? "Verify who ran the test."
                  : "Keep the test. Fix the code."}
            </span>
          </div>
        </div>
        <a href={offline ? "#system-trace" : "/architecture"}>
          Trace the recorded builds <ArrowRight size={16} aria-hidden="true" />
        </a>
      </section>

      <section aria-labelledby="pf-lessons" className="pf-findings">
        <h2 id="pf-lessons">Three decisions behind the design</h2>
        <article>
          <h3>Use an independent calculation</h3>
          <p>
            A report can tell me a test ran. I still need to know what it
            checked. Across {sweep.observations.toLocaleString("en-US")}{" "}
            whole-cent prices from $0 to $100, my comparison found{" "}
            {sweep.candidate} wrong rebates before the repair and {sweep.repair}{" "}
            after. That covers this price range only.
          </p>
          <a
            href={
              offline ? "#evidence-assertion" : "/challenge#evidence-assertion"
            }
          >
            Inspect the assertion <ArrowRight size={16} aria-hidden="true" />
          </a>
        </article>
        <article>
          <h3>Test the first keystroke</h3>
          <p>
            WebKit lost a $333.33 edit and showed $900.00 in the simulator. I
            fixed the focus order and tested the first input. The faulty payment
            code now shows $0.01 after three debits and a rejected fourth
            request. A single debit leaves $666.67.
          </p>
          <a href={offline ? "#payment-focus" : "/regression-story/payment"}>
            Reproduce the focus bug <ArrowRight size={16} aria-hidden="true" />
          </a>
        </article>
        <article>
          <h3>Keep AI advice separate</h3>
          <p>
            Among {study.summary.size} synthetic receipts, the program and test
            shared the same error {sharedErrors.length} times. Local Qwen 3.5
            27B approved {approvals} of those cases. My rule check caught{" "}
            {caught} using the specification that generated the bills. These
            results apply only to this study.
          </p>
          <a href={offline ? "#ai-evaluation" : "/ai-evaluation"}>
            Inspect the first replies{" "}
            <ArrowRight size={16} aria-hidden="true" />
          </a>
        </article>
      </section>
      <div className="pf-foot">
        <p>
          These examples replay saved results. A reviewer owns the release
          decision. No exercise deploys code.
        </p>
        <a href={offline ? "#release-review" : "/publication"}>
          Review PR #9 <ArrowRight size={16} aria-hidden="true" />
        </a>
        <a href={offline ? "#engineering" : "/proof"}>
          Explore engineering evidence{" "}
          <ArrowRight size={16} aria-hidden="true" />
        </a>
      </div>
    </main>
  );
}
