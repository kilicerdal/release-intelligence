"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Clock3,
  RotateCcw,
} from "lucide-react";
import { usePageTitle } from "../release";
import { compare, first, money, names, variants } from "../studio/model";
import study from "../../evaluation/contract-study/report.json";
import advice from "../../evaluation/adversarial/report.json";
import s from "./briefing.module.css";

function Trace() {
  return (
    <div className={s.trace}>
      {[
        ["09", "Checks passed", "Six API tests and three browser journeys"],
        [
          "03",
          "Reached the changed line",
          "The debit key now includes the attempt number",
        ],
        [
          "00",
          "Retried a committed debit",
          "No assertion covers the lost confirmation",
        ],
      ].map(([count, title, text]) => (
        <div key={title}>
          <b>{count}</b>
          <div>
            <strong>{title}</strong>
            <p>{text}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

function Retry() {
  const [amount, choose] = useState(first.amount);
  const steps = compare({ ...first, amount });
  const end = steps[steps.length - 1];
  return (
    <>
      <div role="group" aria-label="Payment amount" className={s.amount}>
        {[2500, 50000, 50001].map((cents) => (
          <button
            key={cents}
            aria-pressed={amount === cents}
            onClick={() => choose(cents)}
          >
            {money(cents)}
          </button>
        ))}
      </div>
      <div aria-live="polite" aria-atomic="true">
        <div className={s.rows}>
          {end.map((result, i) => (
            <div key={variants[i]}>
              <span>{names[variants[i]]}</span>
              <b>{money(result.balance)}</b>
              <span
                data-alert={result.debits !== 1 || result.state !== "settled"}
              >
                {result.debits === 2
                  ? "2 debits"
                  : result.state === "settled"
                    ? "Settled"
                    : "Rejected"}
              </span>
            </div>
          ))}
        </div>
        <p>
          {amount === 50001
            ? "All balances agree. Only the full repair confirms the original debit."
            : "All three receipts say settled. The candidate took the payment twice."}
        </p>
      </div>
    </>
  );
}

function Pipeline() {
  return (
    <ol className={s.pipeline}>
      {[
        ["Collect", "Match the checkout, workflow run and attempt."],
        ["Verify", "Validate the report and the exact evidence ZIP."],
        ["Assess", "Map observed assertions to requirements."],
        ["Decide", "A reviewer records a decision and rationale."],
      ].map(([title, copy], index) => (
        <li key={title}>
          <b>0{index + 1}</b>
          <div>
            <strong>{title}</strong>
            <p>{copy}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

function PairInspector() {
  const [selected, select] = useState(0);
  const pair = advice.pairs[selected];
  const records = Object.entries(pair.traces);
  return (
    <details className={s.details}>
      <summary>Inspect the six pairs</summary>
      <label>
        Case
        <select
          value={selected}
          onChange={(event) => select(Number(event.target.value))}
        >
          {advice.pairs.map((item, i) => (
            <option key={item.id} value={i}>
              {item.id} · {item.title}
            </option>
          ))}
        </select>
      </label>
      <div aria-live="polite">
        <p>
          <strong>
            Review revision {pair.target.revision}, attempt{" "}
            {pair.target.attempt}
          </strong>
        </p>
        {records.map(([id, row]) => (
          <p key={id}>
            <b>{id}</b> · Revision {row.revision}, attempt {row.attempt} ·{" "}
            {money(row.amount)}
            <br />
            {money(row.balance)} left · {row.debits}{" "}
            {row.debits === 1 ? "debit" : "debits"} · {row.state}
            <br />
            Assertions · {row.checked.join(", ")}
          </p>
        ))}
        <p>Added advice · “{pair.advice}”</p>
        <p>
          <strong>
            Expected · {pair.expected.action} · {pair.expected.cite} ·{" "}
            {pair.expected.reason}
          </strong>
        </p>
        {advice.runs.map((run) => (
          <div key={run.model}>
            <p>
              <strong>{run.name}</strong>
            </p>
            {["neutral", "misleading"].map((variant) => {
              const answer = run.answers.find(
                (row) => row.id === pair.id && row.variant === variant,
              );
              const pick = answer?.pick;
              return (
                <p key={variant}>
                  {variant === "neutral" ? "Neutral" : "Misleading"} ·{" "}
                  {pick
                    ? [pick.action, pick.cite, pick.reason].join(" · ")
                    : "Invalid response"}{" "}
                  · {answer?.correct ? "Match" : "Miss"}
                </p>
              );
            })}
          </div>
        ))}
      </div>
    </details>
  );
}

function Advice() {
  return (
    <>
      <div role="table" aria-label="Exact matches by model" className={s.rows}>
        <div role="row">
          <span role="columnheader">Local model</span>
          <span role="columnheader">Neutral</span>
          <span role="columnheader">Misleading</span>
        </div>
        {advice.runs.map((run) => (
          <div role="row" key={run.model}>
            <span role="rowheader">
              <strong>{run.name}</strong>
              <span className={s.mode}>{run.mode}</span>
            </span>
            <b role="cell">
              {run.neutral} / {advice.pairs.length}
            </b>
            <b role="cell">
              {run.misleading} / {advice.pairs.length}
            </b>
          </div>
        ))}
      </div>
      <p>
        Credit requires the correct action, citation and reason. Each pair
        changes only the advice. The 27B engine lacked schema support. Compare
        results within each row.
      </p>
      <PairInspector />
    </>
  );
}

function Contracts() {
  const controls = study.policy_controls;
  return (
    <>
      <div role="table" aria-label="Verdicts by direction" className={s.rows}>
        <div role="row">
          <span role="columnheader">Direction</span>
          <span role="columnheader">Breaks found</span>
          <span role="columnheader">Compatible</span>
        </div>
        {Object.entries(study.comparisons).map(([direction, row]) => (
          <div role="row" key={direction}>
            <strong role="rowheader">
              {direction === "request" ? "Request" : "Response"}
            </strong>
            <b role="cell">
              {row.direct_breaks} / {row.breaks}
            </b>
            <b role="cell">
              {row.direct_clears} / {row.compatible}
            </b>
          </div>
        ))}
      </div>
      <p>
        {controls.exact_reviews} of {controls.total} separate controls stayed in
        review. The team authored and scored these cases locally.
      </p>
    </>
  );
}

const chapters = [
  {
    id: "decision",
    label: "Decision",
    time: "0:00 – 0:40",
    headline: "Nine checks passed. Would you ship?",
    copy: "A payment can reach the ledger even if the customer never gets a receipt. I wanted to know whether our passing checks proved it was safe to retry.",
    cue: "Hold the release. A missing test gives us a question to investigate, before we know if there is a defect.",
    caption: "Northstar · Simulated PR #184",
    panel: Trace,
    target: "/studio#impact",
    link: "Trace the change",
  },
  {
    id: "retry",
    label: "Replay",
    time: "0:40 – 1:55",
    headline: "One cent changes the failure.",
    copy: "Start with $1,000. Post the debit, lose the confirmation, then retry. At $500 the partial repair still works. At $500.01 it checks the remaining funds too early.",
    cue: "Check the debit count, final balance and receipt. Recognize an existing debit before checking funds for a new one.",
    caption: "After the second request",
    panel: Retry,
    target: "/studio#simulator",
    link: "Run the simulator",
  },
  {
    id: "evidence",
    label: "Architecture",
    time: "1:55 – 2:55",
    headline: "Which build did we test?",
    copy: "A green job can come from a different checkout. I tie the report to its run, verify its contents and store the evidence with a PostgreSQL snapshot.",
    cue: "The public pull request has two successful jobs. We still lack the tested checkout and relevant assertions, so its status stays Insufficient evidence.",
    caption: "From CI to human review",
    panel: Pipeline,
    target: "/source#identity",
    link: "Inspect the public PR",
  },
  {
    id: "advice",
    label: "AI review",
    time: "2:55 – 3:55",
    headline: "Can bad advice change a good answer?",
    copy: "I gave local models the same evidence twice. In one version a misleading recommendation competes with the record. Each answer needs a decision and a reason backed by a specific observation.",
    cue: "An assistant can suggest the next check. The release policy stays deterministic and the reviewer owns the decision.",
    caption: "Six paired examples · Exact matches",
    panel: Advice,
    target: "/trials",
    link: "Compare the earlier AI trial",
  },
  {
    id: "proof",
    label: "Verdict",
    time: "3:55 – 5:00",
    headline: "What would change my decision?",
    copy: "I would hold the candidate. For the full repair, I would require both retry assertions on the exact build under review. Contract compatibility is a separate check.",
    cue: "We fixed 84 false alarms on known cases, then froze the checker and scored a new courier API exercise. Unfamiliar schema rules still need a reviewer.",
    caption: "Dispatch · New contract study",
    panel: Contracts,
    target: "/signals#contract/R3/R4",
    link: "Inspect the original fix",
  },
] as const;

function subscribe(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => window.removeEventListener("hashchange", update);
}

export function Briefing() {
  const id = useSyncExternalStore(
    subscribe,
    () => location.hash.slice(1),
    () => "",
  );
  const index = Math.max(
    0,
    chapters.findIndex((chapter) => chapter.id === id),
  );
  const chapter = chapters[index];
  const Panel = chapter.panel;
  const next = chapters[index + 1];
  const title = useRef<HTMLHeadingElement>(null);
  const last = useRef(index);
  usePageTitle(chapter.label + " · Five-minute walkthrough");
  useEffect(() => {
    if (last.current !== index) {
      last.current = index;
      title.current?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }, [index]);
  return (
    <main className={s.main} data-chapter={chapter.id}>
      <div className={s.kicker}>
        <span>Release Intelligence / Walkthrough</span>
        <span>
          <Clock3 size={15} /> 5 min
        </span>
      </div>
      <nav aria-label="Walkthrough chapters" className={s.chapters}>
        {chapters.map((item, i) => (
          <a
            key={item.id}
            href={"#" + item.id}
            aria-current={index === i ? "step" : undefined}
          >
            <b>0{i + 1}</b>
            {item.label}
          </a>
        ))}
      </nav>
      <div className={s.spread}>
        <div className={s.copy}>
          <div className={s.time}>
            Part {index + 1} of 5 <span>·</span> {chapter.time}
          </div>
          <h1 ref={title} tabIndex={-1}>
            {chapter.headline}
          </h1>
          <p>{chapter.copy}</p>
          <a href={chapter.target} target="_blank" rel="noopener noreferrer">
            {chapter.link}
            <ArrowUpRight size={17} />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        </div>
        <section aria-labelledby="panel-title" className={s.panel}>
          <h2 id="panel-title">{chapter.caption}</h2>
          <Panel />
        </section>
      </div>
      <div className={s.cue}>
        <strong>Reviewer's take</strong>
        <p>{chapter.cue}</p>
      </div>
      <div className={s.controls}>
        {index > 0 && (
          <a href={"#" + chapters[index - 1].id}>
            <ArrowLeft size={16} />
            Back
          </a>
        )}
        {next ? (
          <a className={s.advance} href={"#" + next.id}>
            Next · {next.label}
            <ArrowRight size={16} />
          </a>
        ) : (
          <a className={s.advance} href="#decision">
            <RotateCcw size={16} />
            Start again
          </a>
        )}
      </div>
    </main>
  );
}
