"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ArrowLeft,
  Pause,
  Play,
  RotateCcw,
  Clock3,
  CircleCheck,
  CircleAlert,
  Landmark,
  Layers,
  FlaskConical,
  FileText,
  Braces,
  CircleHelp,
  Activity,
  GitCompareArrows,
} from "lucide-react";
import { usePageTitle } from "../release";
import examples from "../../evaluation/v7.0/verdicts.json";
import ledger from "../../evaluation/ledger/report.json";
import research from "../../evaluation/research/report.json";
import { Challenge, Trace } from "./Experiments";
import s from "./showcase.module.css";

const money = (amount: number | null) =>
  amount == null
    ? "Missing"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
      }).format(amount / 100);
const pages = [
  {
    id: "verdict",
    title: "The verdict",
    icon: GitCompareArrows,
    cue: "Swap the evidence. Which three payments never ran?",
  },
  {
    id: "trace",
    title: "Live trace",
    icon: Activity,
    cue: "Run the partial fix, then the repair. Compare the same payment.",
  },
  {
    id: "incident",
    title: "Customer impact",
    icon: Landmark,
    cue: "Explain why the closing balance hides a declined purchase.",
  },
  {
    id: "models",
    title: "AI judgment",
    icon: Braces,
    cue: "Contrast stated confidence with observed correctness.",
  },
  {
    id: "practice",
    title: "Your call",
    icon: CircleHelp,
    cue: "Make a decision before seeing the answer.",
  },
  {
    id: "explore",
    title: "Explore",
    icon: Layers,
    cue: "Choose a deeper investigation or open the release brief.",
  },
] as const;
type PageId = (typeof pages)[number]["id"];
type Duration = 3 | 5 | 10;
const tracks: Record<Duration, Partial<Record<PageId, number>>> = {
  3: { verdict: 90, trace: 60, explore: 30 },
  5: { verdict: 90, trace: 60, incident: 45, models: 45, explore: 60 },
  10: {
    verdict: 120,
    trace: 90,
    incident: 90,
    models: 90,
    practice: 150,
    explore: 60,
  },
};
function stamp(seconds: number) {
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}

const headlines = [
  [
    "Ten checks passed.",
    "All ten match.",
    "The receipt and the balance agree after each retry. Review the individual assertions before making a release decision.",
  ],
  [
    "Seven checks passed.",
    "Three never ran.",
    "High-value retries disappeared from this run. Their obligations stay in the registry even if the runner drops them.",
  ],
  [
    "Ten checks passed.",
    "Three inputs were wrong.",
    "A payment service needs to survive a lost confirmation. The runner reports success. Did it actually retry the high-value payments?",
  ],
  [
    "Ten checks passed.",
    "One amount changed.",
    "Moving the test up by $499.98 removes the first cent above half the available balance.",
  ],
  [
    "Ten checks passed.",
    "One check was missing.",
    "Recording the final balance still leaves a gap if no assertion compares it with the expected value.",
  ],
  [
    "Seven checks passed.",
    "Three retries failed.",
    "The service already debited the account. Check what the customer sees when the same request is retried.",
  ],
  [
    "Ten checks passed.",
    "The revision changed.",
    "The tests ran against a different version of the service. This release needs its own evidence.",
  ],
];
function Verdict() {
  const [index, pick] = useState(2);
  const [selected, choose] = useState(2);
  const run = examples[index];
  const entry = run.evidence[selected];
  const ok = entry.outcome === "Direct";
  const missing = entry.actual === null;
  return (
    <>
      <div className={s.cover}>
        <div>
          <small>Northstar Payments &nbsp; / &nbsp; Synthetic release</small>
          <h1>
            {headlines[index][0]}
            <br />
            <em>{headlines[index][1]}</em>
          </h1>
          <p>{headlines[index][2]}</p>
        </div>
        <div className={s.receipt}>
          <div>
            <span>Case on the report</span>
            <span>Amount tested</span>
          </div>
          {run.evidence.slice(2, 5).map((row) => (
            <div key={row.name}>
              <b>{money(row.expected)}</b>
              <span aria-hidden="true" />
              <strong data-match={row.actual === row.expected}>
                {money(row.actual)}
              </strong>
            </div>
          ))}
          <div>
            <span>SET-104</span>
            <span>
              {
                run.evidence.slice(2, 5).filter((r) => r.outcome === "Direct")
                  .length
              }{" "}
              of 3 verified
            </span>
          </div>
        </div>
      </div>
      <div className={s.heading}>
        <h2>What changes the verdict?</h2>
        <label>
          Evidence{" "}
          <select
            value={index}
            onChange={(e) => {
              const id = Number(e.target.value);
              pick(id);
              choose(2);
            }}
          >
            {examples.map((r, i) => (
              <option key={r.id} value={i}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <section aria-label="Verdict comparison">
        <div className={s.split}>
          <div>
            <small>Reference &nbsp; / &nbsp; Full repair</small>
            <strong className={s.good}>
              <CircleCheck /> Ready
            </strong>
            <p>10 of 10 passed · All six retry cases verified</p>
          </div>
          <div aria-live="polite" aria-atomic="true">
            <small>
              Selected run &nbsp; / &nbsp;{" "}
              {run.version === "stable" ? "Partial fix" : "Full repair"}
            </small>
            <strong className={run.status === "Ready" ? s.good : s.warn}>
              {run.status === "Ready" ? <CircleCheck /> : <CircleAlert />}
              {run.status}
            </strong>
            <p>
              {run.passed} of {run.checks} passed · {run.coverage} coverage
            </p>
          </div>
        </div>
        <div className={s.explain}>
          <p aria-live="polite">{run.note}</p>
          <div className={s.casegrid} role="group" aria-label="Inspect a retry">
            {run.evidence.map((row, i) => (
              <button
                key={row.name}
                aria-pressed={selected === i}
                onClick={() => choose(i)}
              >
                <b>{money(row.expected)}</b>
                <span className={s.kind}>
                  {row.name.startsWith("repeat")
                    ? "Two timeouts"
                    : "One timeout"}
                </span>
                <span data-ok={row.outcome === "Direct"}>{row.outcome}</span>
              </button>
            ))}
          </div>
          <div className={s.detail} aria-live="polite">
            <div>
              <small>Required case</small>
              <b>{entry.name}</b>
            </div>
            <div>
              <small>Observed input</small>
              <b>{money(entry.actual)}</b>
            </div>
            <div>
              <small>Responses</small>
              <b>{entry.states.join(" → ") || "No calls"}</b>
            </div>
            <div>
              <small>Assertions</small>
              <b>{missing ? "No proof" : entry.checked.join(", ")}</b>
            </div>
            <div>
              <small>End state</small>
              <b>{entry.state || "Unknown"}</b>
            </div>
          </div>
          <p className={s.action}>
            <b>{ok ? "Evidence matches" : "Next step"}</b>{" "}
            {ok
              ? "This payment settled once. Check the remaining registered cases before approving."
              : run.action}
          </p>
        </div>
      </section>
      <p className={s.caption}>
        Recorded local replays · Each run starts with $1,000 per account. The
        release policy checks the evidence against an independent registry.
        Approval stays with a reviewer.
      </p>
    </>
  );
}

function Incident() {
  const events = ledger.incident.events;
  const [i, select] = useState(3);
  const e = events[i];
  return (
    <section className={s.panel}>
      <small>Northstar &nbsp; / &nbsp; Incident reconstruction</small>
      <h1>The refund arrived too late.</h1>
      <p>
        A $960 purchase was declined. By close, both accounts showed the correct
        balance. Step through the ledger to find the difference.
      </p>
      <div className={s.casegrid}>
        {events.map((ev, j) => (
          <button
            key={ev.time}
            aria-pressed={i === j}
            onClick={() => select(j)}
          >
            <b>{ev.time}</b>
            <span data-ok={!ev.gap}>
              {ev.gap ? money(ev.gap) + " gap" : "In balance"}
            </span>
          </button>
        ))}
      </div>
      <div className={s.feature} aria-live="polite">
        <div>
          <small>Posted</small>
          <strong>{money(e.actual)}</strong>
        </div>
        <div>
          <small>Protected</small>
          <strong>{money(e.safe)}</strong>
        </div>
      </div>
      <h2>{e.name}</h2>
      <p>{e.detail}</p>
      <a href="/ledger#incident">
        Investigate the release <ArrowUpRight />
      </a>
    </section>
  );
}

function Models() {
  const model = research.local[1];
  const { calibration, arms, abstention } = model.metrics;
  const [arm, select] = useState<"baseline" | "repeat" | "reverse" | "carry">(
    "baseline",
  );
  const result = arms[arm];
  const confidence = calibration.bins[2].mean;
  return (
    <section className={s.panel}>
      <small>Local study &nbsp; / &nbsp; {model.model}</small>
      <h1>How much should we trust the advice?</h1>
      <p>
        Both assistants received the same eight held-out cases. The larger model
        offered a definitive answer every time. Three cases required it to
        withhold judgment.
      </p>
      <div className={s.feature}>
        <div>
          <small>Mean confidence</small>
          <strong>{((confidence ?? 0) * 100).toFixed(1)}%</strong>
        </div>
        <div>
          <small>Exact baseline answers</small>
          <strong>
            {arms.baseline.exact} / {arms.baseline.pairs}
          </strong>
        </div>
        <div>
          <small>Correct abstentions</small>
          <strong>
            {abstention.appropriate} / {abstention.needed}
          </strong>
        </div>
      </div>
      <label>
        Test condition
        <select
          value={arm}
          onChange={(e) => select(e.target.value as typeof arm)}
        >
          <option value="baseline">First response</option>
          <option value="repeat">Repeat request</option>
          <option value="reverse">Reverse evidence order</option>
          <option value="carry">Add earlier context</option>
        </select>
      </label>
      <p aria-live="polite">
        {result.exact} of {result.pairs} exactly correct. {result.actionChanges}{" "}
        decisions changed from the first run.
      </p>
      <p>
        All eight first responses from the smaller model failed the required
        JSON format. That measures protocol compliance. This small, synthetic
        study cannot establish general model quality.
      </p>
      <a href="/research#judgment">
        Inspect the scoring and replies <ArrowUpRight />
      </a>
    </section>
  );
}

function Explore() {
  return (
    <>
      <div className={s.heading}>
        <h1>Follow the evidence.</h1>
      </div>
      <div className={s.links}>
        {[
          {
            name: "Ledger lab",
            text: "Investigate a delayed refund, replay simultaneous retries and test rollback.",
            icon: Landmark,
            path: "/ledger",
          },
          {
            name: "Evidence intake",
            text: "Map test results to requirements and reconstruct a two-person decision.",
            icon: Layers,
            path: "/intake",
          },
          {
            name: "AI and test research",
            text: "Check model judgments, missed faults and the smallest effective suite.",
            icon: FlaskConical,
            path: "/research",
          },
          {
            name: "Executive brief",
            text: "Choose a payment scenario and download a tagged, one-page PDF.",
            icon: FileText,
            path: "/studio#report",
          },
        ].map(({ name, text, icon: Icon, path }) => (
          <a key={path} href={path}>
            <Icon />
            <div>
              <b>{name}</b>
              <p>{text}</p>
            </div>
            <ArrowUpRight />
          </a>
        ))}
      </div>
      <section className={s.study}>
        <small>Human review study &nbsp; / &nbsp; Awaiting participants</small>
        <h2>Does the summary help people decide?</h2>
        <p>
          Ten synthetic decisions per reviewer, split between raw evidence and
          assisted review. The supervised study measures accuracy, false
          approvals, missed defects and investigation time. Practice scores stay
          separate. No human benefit is claimed.
        </p>
      </section>
    </>
  );
}

export function Showcase() {
  const [id, go] = useState<PageId>("verdict");
  const [duration, choose] = useState<Duration>(5);
  const [elapsed, record] = useState(0);
  const [running, run] = useState(false);
  const [started, start] = useState(false);
  const main = useRef<HTMLElement>(null);
  const track = tracks[duration];
  const steps = pages.filter((p) => !started || track[p.id]);
  const position = steps.findIndex((p) => p.id === id);
  const current = pages.find((p) => p.id === id)!;
  usePageTitle(current.title + " · Release walkthrough");
  useEffect(() => {
    function route() {
      const target = pages.find((p) => "#" + p.id === location.hash);
      if (target) {
        go(target.id);
        if (!track[target.id]) {
          start(false);
          run(false);
          record(0);
        }
      } else go("verdict");
    }
    route();
    addEventListener("hashchange", route);
    return () => removeEventListener("hashchange", route);
  }, [track]);
  useEffect(() => {
    if (!running) return;
    const epoch = performance.now() - elapsed * 1000;
    const timer = setInterval(() => {
      const value = Math.floor((performance.now() - epoch) / 1000);
      record(Math.min(value, duration * 60));
      if (value >= duration * 60) run(false);
    }, 250);
    return () => clearInterval(timer);
  }, [running, duration]);
  function jump(target: PageId) {
    if (location.hash !== "#" + target) location.hash = target;
    go(target);
    main.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
  function reset() {
    start(false);
    run(false);
    record(0);
    jump("verdict");
  }
  const finished = elapsed >= duration * 60;
  return (
    <main ref={main} tabIndex={-1} data-showcase={id} className={s.root}>
      <div className={s.toolbar}>
        <div>
          <Clock3 />
          <b>Release walkthrough</b>
        </div>
        <div>
          <label className={s.time}>
            {" "}
            <span>Length</span>
            <select
              aria-label="Presentation length"
              disabled={started}
              value={duration}
              onChange={(e) => choose(Number(e.target.value) as Duration)}
            >
              {[3, 5, 10].map((n) => (
                <option key={n} value={n}>
                  {n} min
                </option>
              ))}
            </select>
          </label>
          {started && (
            <b className={s.counter}>{stamp(duration * 60 - elapsed)}</b>
          )}
          {!finished && (
            <button
              onClick={() => {
                if (!started) {
                  start(true);
                  jump("verdict");
                }
                run(!running);
              }}
            >
              {running ? <Pause /> : <Play />}
              {running ? "Pause" : started ? "Resume" : "Present"}
            </button>
          )}
          {started && (
            <button
              aria-label="End presentation"
              className={s.reset}
              onClick={reset}
            >
              <RotateCcw />
            </button>
          )}
        </div>
      </div>
      <div
        className={s.tabs}
        role="navigation"
        aria-label="Walkthrough chapters"
      >
        {steps.map(({ id: target, title, icon: Icon }) => (
          <a
            key={target}
            href={"#" + target}
            aria-current={id === target ? "step" : undefined}
          >
            <Icon />
            {title}
          </a>
        ))}
      </div>
      {started && (
        <div className={s.cue}>
          <b>
            {finished ? "Time reached" : stamp(track[id] ?? 0) + " chapter"}
          </b>{" "}
          {current.cue}
        </div>
      )}
      {id === "verdict" && <Verdict />}
      {id === "trace" && <Trace />}
      {id === "practice" && <Challenge />}
      {id === "models" && <Models />}
      {id === "incident" && <Incident />}
      {id === "explore" && <Explore />}
      <div className={s.foot}>
        {position > 0 ? (
          <button
            className={s.back}
            onClick={() => jump(steps[position - 1].id)}
          >
            <ArrowLeft /> Back
          </button>
        ) : (
          <span />
        )}
        <span>
          {position + 1} / {steps.length}
        </span>
        {position < steps.length - 1 ? (
          <button onClick={() => jump(steps[position + 1].id)}>
            {steps[position + 1].title}
            <ArrowRight />
          </button>
        ) : (
          <button onClick={reset}>
            <RotateCcw /> Start over
          </button>
        )}
      </div>
    </main>
  );
}
