"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  Activity,
  ListChecks,
  Layers,
  Gauge,
  FileText,
  Dices,
  RotateCcw,
  Check,
  GitBranch,
  CircleAlert,
  ShieldCheck,
} from "lucide-react";
import { Receipt, Comparison, Timeline } from "./Comparison";
import { Handoff } from "./Handoff";
import { Guide, Architecture, Evidence } from "./Workspaces";
import { Canary, Blind } from "./Experiments";
import {
  type Decision,
  decisions,
  candidate,
  repaired,
  full,
  trace,
  consequence,
  scenario,
  alternatives,
  originalPicks,
  stages,
  probes,
  detects,
  usd,
  count,
} from "./model";

export const sections = [
  ["incident", "Release decision", Activity],
  ["canary", "Rollout", Gauge],
  ["blind", "Blind test", Dices],
  ["proofs", "Evidence tour", ListChecks],
  ["systems", "Architecture", Layers],
  ["dossier", "Report", FileText],
] as const;
function Scenario({
  decision,
  alt,
  compare,
  requested,
  request,
  test,
  setTest,
  choose,
  step,
  move,
  picks,
  select,
  offline,
}: {
  decision: Decision;
  alt: number;
  compare: (i: number) => void;
  requested: number | null;
  request: (i: number | null) => void;
  test: number;
  setTest: (n: number) => void;
  choose: (d: Decision) => void;
  step: number;
  move: (n: number) => void;
  picks: number[];
  select: (s: number[]) => void;
  offline: boolean;
}) {
  const result = consequence(decision);
  const exposed = result?.affected;
  const caught = detects(picks);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (step) heading.current?.focus();
  }, [step]);
  return (
    <>
      <div className="ir-track">
        {stages.map((s, i) => (
          <button
            key={s}
            disabled={i > step}
            aria-current={step === i ? "step" : undefined}
            onClick={() => move(i)}
          >
            <span>{i < step ? <Check size={14} /> : i + 1}</span>
            {s}
          </button>
        ))}
      </div>
      {!step ? (
        <div className="ir-hero">
          <section>
            <div className="ir-tag">
              <GitBranch size={16} /> Monday · 09:45 &nbsp; / &nbsp; Candidate
              08
            </div>
            <h1>Would you approve this release?</h1>
            <p>
              Two people can request a refund on the same order. Each request
              passed in isolation. You have 15 minutes until the simulated
              rollout.
            </p>
            <div className="ir-choices">
              {decisions.map((d, i) => (
                <button
                  key={d}
                  className={i === 1 ? "ir-primary" : ""}
                  onClick={() => {
                    choose(d);
                    compare(d === "Approve release" ? 2 : 0);
                    request(null);
                    select(originalPicks);
                    if (d !== "Request a test") move(1);
                  }}
                >
                  {d}
                  {i === 1 && <ArrowRight size={17} />}
                </button>
              ))}
            </div>
            {decision === "Request a test" && (
              <div className="ir-more">
                <label>
                  Choose one additional check
                  <select
                    value={test}
                    onChange={(e) => setTest(Number(e.target.value))}
                  >
                    {probes.map((name, i) => (
                      <option key={name} value={i}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  className="ir-primary"
                  onClick={() => {
                    request(test);
                    select([...new Set([...originalPicks, test])]);
                    move(1);
                  }}
                >
                  Run check
                </button>
              </div>
            )}
          </section>
          <aside className="ir-ticket">
            <div className="ir-line">
              <span className="ir-tag">Candidate checks</span>
              <span className="ir-good">Passed</span>
            </div>
            <div className="ir-score">
              3 <span>/ 3</span>
            </div>
            {probes.slice(0, 3).map((p) => (
              <div className="ir-line" key={p}>
                <span>{p}</span>
                <Check className="ir-check" size={18} />
              </div>
            ))}
            <div className="ir-rule">
              <ShieldCheck size={21} />
              <div>
                <b>PAYMENT-482</b>
                <p>
                  All refunds combined must stay within the original payment.
                </p>
              </div>
            </div>
          </aside>
        </div>
      ) : (
        <div className={step === 2 ? "ir-paired" : "ir-grid"}>
          <section className="ir-panel">
            <div className="ir-tag">
              {" "}
              {
                ["", "Monday · 10:03", "Tuesday · 11:20", "Wednesday · 14:00"][
                  step
                ]
              }{" "}
              &nbsp; / &nbsp; {decision}
            </div>
            <h1 ref={heading} tabIndex={-1}>
              {
                [
                  "",
                  "Both read " + usd(trace.original) + ".",
                  "Check again before posting.",
                  exposed
                    ? "Rollback leaves money outstanding."
                    : "The release stayed on hold.",
                ][step]
              }
            </h1>
            {step === 1 && (
              <>
                <p>
                  {exposed
                    ? "Your rollout reached " +
                      count(full.exposed) +
                      " orders. " +
                      full.differences +
                      " received excess credit."
                    : "You kept the release off customer accounts. The shadow replay uncovered " +
                      full.differences +
                      " affected orders."}{" "}
                  {requested !== null &&
                    (detects([requested])
                      ? "Your extra check caught the defect."
                      : "Your extra check passed. It missed the overlapping requests.")}
                </p>
                <ol className="ir-timeline">
                  <li>
                    <b>01</b>{" "}
                    <span>
                      Worker A reads {usd(trace.original)} and requests{" "}
                      {usd(trace.requests[0])}.
                    </span>
                  </li>
                  <li>
                    <b>02</b>{" "}
                    <span>
                      Worker B also sees {usd(trace.original)} and requests{" "}
                      {usd(trace.requests[1])}.
                    </span>
                  </li>
                  <li>
                    <b>03</b>{" "}
                    <span>
                      A posts {usd(trace.candidate.postings[0])}. Only{" "}
                      {usd(trace.original - trace.candidate.postings[0])}{" "}
                      remains.
                    </span>
                  </li>
                  <li>
                    <b>04</b>{" "}
                    <span>
                      B uses its original snapshot and posts{" "}
                      {usd(trace.candidate.postings[1])}.
                    </span>
                  </li>
                </ol>
                <button className="ir-primary" onClick={() => move(2)}>
                  Apply the repair <ArrowRight size={17} />
                </button>
              </>
            )}
            {step === 2 && (
              <>
                <p>
                  Serialize the two writes. The second worker now reads{" "}
                  {usd(trace.original - trace.repair.postings[0])} and declines
                  the {usd(trace.requests[1])} request. A valid{" "}
                  {usd(trace.original - trace.repair.postings[0])} request must
                  still succeed.
                </p>
                <Comparison />
                <p>
                  <b>Replay · {count(repaired.exposed)} paired orders.</b>{" "}
                  {repaired.differences} differences after repair. The original
                  release diverged {full.differences} times.
                </p>
                <button className="ir-primary" onClick={() => move(3)}>
                  Check customer balances <ArrowRight size={17} />
                </button>
              </>
            )}
            {step === 3 && (
              <>
                <p>
                  {exposed
                    ? "Stopping the defective code left " +
                      usd(result!.excessCents) +
                      " in excess credits. The simulator reconciled each order against its original payment."
                    : "The candidate changed no customer records. Compare that outcome with approving the untested path."}
                </p>
                <div className="ir-note">
                  <b>
                    After reconciliation · {usd(result!.outstandingCents)}{" "}
                    outstanding
                  </b>
                  <p>
                    {result!.corrections} correction entries.{" "}
                    {exposed
                      ? "Repeating recovery added " +
                        candidate.repeatedPosts +
                        " more."
                      : "No customer balances needed correction."}
                  </p>
                </div>
                <div className="ir-actions">
                  <a href="#dossier" className="ir-primary">
                    Create handoff <ArrowRight size={17} />
                  </a>
                  <button
                    onClick={() => {
                      move(0);
                      choose("");
                      select(originalPicks);
                      request(null);
                      setTest(3);
                      compare(0);
                    }}
                  >
                    <RotateCcw size={16} /> Start over
                  </button>
                </div>
              </>
            )}
          </section>
          {step === 1 && <Receipt />}
          {step === 3 && (
            <section className="ir-panel">
              <h2>Replay a different call</h2>
              <label>
                Alternative rollout
                <select value={alt} onChange={(e) => compare(+e.target.value)}>
                  {alternatives.map((label, index) => (
                    <option
                      key={label}
                      value={index}
                      disabled={index === (exposed ? 0 : 2)}
                    >
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <div className="ir-score" aria-live="polite">
                {usd(scenario(alt).excessCents)}
              </div>
              <p>
                Hypothetical excess credit before recovery. Your first decision
                exposed {usd(result!.excessCents)}.
              </p>
              <a href="#canary">Inspect rollout stages →</a>
            </section>
          )}
        </div>
      )}
      {step > 0 && <Timeline key={step} step={step} decision={decision} />}
      {step > 0 && (
        <section className="ir-panel ir-plan">
          <div>
            <h2>Change the test selection</h2>
            <p>Replay the same candidate with a different set of assertions.</p>
          </div>
          <div className="ir-actions">
            {probes.map((p, i) => (
              <button
                key={p}
                aria-pressed={picks.includes(i)}
                onClick={() =>
                  select(
                    picks.includes(i)
                      ? picks.filter((n) => n !== i)
                      : [...picks, i],
                  )
                }
              >
                {picks.includes(i) && <Check size={16} />}
                {p}
              </button>
            ))}
          </div>
          <p role="status" className={caught ? "ir-good" : "ir-bad"}>
            {caught ? "Defect detected" : "No protection against the race"} ·{" "}
            {picks.length} of 5 checks selected
          </p>
          {!offline && <a href="/judgment">Test the AI reviewer →</a>}
        </section>
      )}
    </>
  );
}
export function Incident({ offline = false }: { offline?: boolean }) {
  const [test, setTest] = useState(3);
  const [alt, compare] = useState(0);
  const [requested, request] = useState<number | null>(null);
  const [tab, setTab] = useState("incident"),
    [decision, choose] = useState<Decision>(""),
    [step, move] = useState(0),
    [picks, select] = useState(originalPicks);
  const focus = useRef<HTMLElement>(null);
  useEffect(() => {
    function sync() {
      setTab(
        sections.find(([id]) => "#" + id === location.hash)?.[0] || "incident",
      );
    }
    function change() {
      sync();
      focus.current?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
    sync();
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  return (
    <main className="ir" data-incident={tab} tabIndex={-1} ref={focus}>
      <div className="ir-line ir-head">
        <b>
          Incident room <span>/ Northstar</span>
        </b>
        <span className="ir-tag">Synthetic refund scenario from v8.4</span>
      </div>
      <nav aria-label="Incident room">
        {sections.map(([id, title, Icon]) => (
          <a
            key={id}
            href={"#" + id}
            aria-current={id === tab ? "page" : undefined}
          >
            <Icon size={16} />
            {title}
          </a>
        ))}
      </nav>
      {tab === "incident" && (
        <Scenario
          {...{
            decision,
            alt,
            compare,
            requested,
            request,
            test,
            setTest,
            choose,
            step,
            move,
            picks,
            select,
            offline,
          }}
        />
      )}
      {tab === "canary" && <Canary />}
      {tab === "blind" && <Blind />}
      {tab === "proofs" && <Guide />}
      {tab === "systems" && <Architecture />}
      {tab === "dossier" && (
        <>
          <Handoff {...{ decision, step, picks, requested, alt }} />
          <Evidence offline={offline} />
        </>
      )}
      <footer>
        <span>
          <CircleAlert size={15} />{" "}
          {offline
            ? "Offline replay · no network requests"
            : "Training environment · no real payments"}
        </span>
        <a href={offline ? "#decision" : "/studio"}>
          Original nine-check tour →
        </a>
      </footer>
    </main>
  );
}
