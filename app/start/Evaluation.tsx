"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowLeft,
  Check,
  Timer,
  RotateCcw,
  ExternalLink,
  FileCheck2,
  Pause,
  Play,
} from "lucide-react";
import probes from "../../evaluation/v8.0/probes.json";
import replay from "../../evaluation/v8.0/rollout.json";
import { useRunQuery, usd } from "../release";

const { candidate, repair, challenge } = replay;
const first = candidate.incidents[0];
const cap = challenge[0].original;
const total = first.postings.reduce((sum, value) => sum + value, 0);
const last = candidate.waves[candidate.waves.length - 1];
const after = repair.waves[repair.waves.length - 1];
const checks = probes.filter((row) => !row.failed);
const steps = [
  {
    title: "Read the release",
    prompt: "Would you approve this change?",
    body: "Two people can request a refund on the same order. Each request passed on its own. Choose the evidence you need before a rollout.",
    facts: checks.map((row) => [row.label, "Passed"]),
    options: ["Approve on the three checks", "Hold for a concurrent test"],
    answer: 1,
    reason:
      "The checks never establish what happens when two workers read the same available balance. Ask for a concurrent refund and inspect the actual credits.",
    path: "/incident",
    link: "Open the incident",
    command: "./ri analyze --base main --head candidate --enforce",
  },
  {
    title: "Trace the credits",
    prompt: "What did the customer receive?",
    body:
      "Order " +
      first.id +
      " had two successful responses. Reconcile both postings against the original payment.",
    facts: [
      ["Payment", usd(cap)],
      ...first.postings.map((value, i) => [
        "Credit " + (i + 1) + " · HTTP " + first.actual[i],
        usd(value),
      ]),
    ],
    options: [usd(total) + " in credits", usd(cap) + " in credits"],
    answer: 0,
    reason:
      "The account received " +
      usd(total - cap) +
      " too much. Counting receipts tells you both requests finished. It cannot establish that the order stayed within its cap.",
    path: "/incident#canary",
    link: "Inspect rollout",
    command: "./ri reproduce PAYMENT-482",
  },
  {
    title: "Challenge the repair",
    prompt: "Which repair preserves valid refunds?",
    body: "The first request posts before the second. The service must reject an excess cent and still accept a split at the exact limit.",
    facts: challenge
      .slice(0, 2)
      .map((row) => [
        row.requests.map(usd).join(" + "),
        row.expected.join(" → "),
      ]),
    options: [
      "Decline every second request",
      "Recheck available funds at write time",
    ],
    answer: 1,
    reason:
      "A blanket rejection would also block the valid " +
      usd(challenge[1].requests[1]) +
      " refund. Compare statuses and each ordered posting with an independent calculation.",
    path: "/incident#systems",
    link: "Inspect architecture",
    command: "./ri verify --repair PAYMENT-482",
  },
  {
    title: "Measure the damage",
    prompt: "Does rollback settle the accounts?",
    body: "Suppose you shipped the candidate to every order. Reverting the code stops new exposure. Check what remains on the ledger.",
    facts: [
      ["Orders", last.exposed.toLocaleString("en-US")],
      ["Divergent orders", String(last.differences)],
      ["Excess after rollback", usd(candidate.rollbackRemaining)],
    ],
    options: [
      "Reconcile the affected orders",
      "Close the incident at rollback",
    ],
    answer: 0,
    reason:
      "The simulated reconciliation needed " +
      candidate.corrections.length +
      " corrections. Repeating it added " +
      candidate.repeatedPosts +
      " entries. Test recovery twice to check that the same correction cannot post again.",
    path: "/incident#canary",
    link: "Inspect recovery",
    command: `./ri analyze --base main --head candidate
.venv/bin/python -m assurance.rollout verify
.venv/bin/python -c "import json; print(json.load(open('evaluation/v8.0/rollout.json'))['candidate']['rollbackRemaining'])"`,
  },
  {
    title: "Defend the verdict",
    prompt: "What can you claim?",
    body: "The repair survived this synthetic traffic pattern. A reviewer asks if the result guarantees a safe rollout.",
    facts: [
      ["Candidate differences", String(last.differences)],
      ["Repair differences", String(after.differences)],
      ["Orders replayed", after.exposed.toLocaleString("en-US")],
    ],
    options: [
      "All production schedules are safe",
      "The repair passed this replay",
    ],
    answer: 1,
    reason:
      "The replay covers specific orders and a fixed write order. Additional schedules, real traffic and an accountable reviewer are separate sources of evidence.",
    path: "/incident#dossier",
    link: "Inspect report",
    command: "./ri analyze --base main --head repair --enforce",
  },
];
function Clock({ finished }: { finished: boolean }) {
  const [elapsed, update] = useState(0),
    [running, toggle] = useState(false);
  useEffect(() => {
    if (!running || finished) return;
    const anchor = performance.now();
    const initial = elapsed;
    const timer = setInterval(() => {
      const next = initial + Math.floor((performance.now() - anchor) / 1000);
      if (next !== elapsed) update(next);
    }, 250);
    return () => clearInterval(timer);
  }, [running, finished]);
  if (finished) return <span>Completed</span>;
  return (
    <button className="ev-clock" onClick={() => toggle(!running)}>
      {running ? <Pause /> : elapsed ? <Play /> : <Timer />}
      {!running && !elapsed ? (
        "Start timer"
      ) : (
        <>
          {running ? "Pause" : "Resume"} {Math.floor(elapsed / 60)}:
          {String(elapsed % 60).padStart(2, "0")}
        </>
      )}
    </button>
  );
}

export function Evaluation() {
  const [index, go] = useState(0),
    [answers, save] = useState<number[]>([]),
    [session, reset] = useState(0);
  const query = useRunQuery();
  const heading = useRef<HTMLHeadingElement>(null);
  const step = steps[index];
  const selected = answers[index];
  const correct = answers.filter((n, i) => steps[i].answer === n).length;
  function move(next: number) {
    go(next);
    requestAnimationFrame(() => heading.current?.focus());
  }
  function restart() {
    save([]);
    reset(session + 1);
    move(0);
  }
  return (
    <main className="ev" data-evaluation={index}>
      <div className="ev-bar">
        <span>Technical evaluation · 5 min</span>
        <Clock key={session} finished={!step} />
      </div>
      <a className="ev-executive" href={"/decision" + query}>
        Executive overview and guided investigation <ArrowRight size={16} />
      </a>
      <div className="ev-progress" aria-hidden="true">
        {steps.map((s, i) => (
          <i
            key={s.title}
            data-state={
              i === index ? "here" : i < answers.length ? "done" : "pending"
            }
          />
        ))}
      </div>
      {step ? (
        <>
          <div className="ev-sub">
            0{index + 1} / 05 &nbsp; · &nbsp; {step.title}
          </div>
          <h1 ref={heading} tabIndex={-1}>
            {step.prompt}
          </h1>
          <p className="ev-lead">{step.body}</p>
          <div className="ev-grid">
            <section className="ev-evidence">
              <h2>
                <FileCheck2 /> PAYMENT-482
              </h2>
              <dl>
                {step.facts.map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <span>Recorded evidence · Synthetic refunds</span>
            </section>
            <div className="ev-options">
              <h2>
                {selected === undefined ? "Your call" : "Your first answer"}
              </h2>
              {step.options.map((option, i) => (
                <button
                  key={option}
                  aria-pressed={selected === i}
                  aria-disabled={selected !== undefined}
                  onClick={() => {
                    if (selected === undefined) save([...answers, i]);
                  }}
                >
                  <span>{selected === i ? <Check /> : i ? "B" : "A"}</span>
                  {option}
                </button>
              ))}
              <div aria-live="polite">
                {selected !== undefined && (
                  <div className="ev-feedback">
                    <strong>
                      {selected === step.answer
                        ? "Supported by the evidence"
                        : "Revisit this decision"}
                    </strong>
                    <p>{step.reason}</p>
                    <div className="ev-links">
                      <a
                        href={step.path.replace(
                          "/incident",
                          "/incident" + query,
                        )}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {step.link}
                        <ExternalLink />
                        <span className="sr-only"> in a new tab</span>
                      </a>
                      <button onClick={() => move(index + 1)}>
                        {index === 4 ? "See summary" : "Next"} <ArrowRight />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      ) : (
        <>
          <div className="ev-sub">Review complete · PAYMENT-482</div>
          <h1 ref={heading} tabIndex={-1}>
            {correct} of 5 decisions supported
          </h1>
          <p className="ev-lead">
            Reproduce each finding from the project root. A blocked release
            deliberately exits with code 1.
          </p>
          {steps.map((item, i) => (
            <details className="ev-result" key={item.title}>
              <summary>
                {answers[i] === item.answer ? "Confirmed" : "Revisit"} ·{" "}
                {item.title}
              </summary>
              <p>Your choice · {item.options[answers[i]]}</p>
              <strong>{item.options[item.answer]}</strong>
              <p>{item.reason}</p>
              <pre>{item.command}</pre>
            </details>
          ))}
          <a className="ev-continue" href={"/incident" + query}>
            Run the full investigation <ArrowRight />
          </a>
        </>
      )}
      <a className="ev-continue" href={"/investigate" + query}>
        Open release investigations <ArrowRight />
      </a>
      <div className="ev-bottom">
        {index > 0 && (
          <button className="plain" onClick={() => move(index - 1)}>
            <ArrowLeft />
            Back
          </button>
        )}
        <span>Self-check only. Answers stay on this page.</span>
        {!!answers.length && (
          <button className="plain" onClick={restart}>
            <RotateCcw />
            Restart
          </button>
        )}
      </div>
    </main>
  );
}
