import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Pause,
  Play,
  RotateCcw,
  X,
  GitMerge,
  GitBranch,
  Check,
  ShieldAlert,
} from "lucide-react";
import git from "../../evaluation/v10/history/report.json";
import { baseline, policies, sum } from "./replay";
import { full, candidate, count, trace, probes } from "../incident/model";
import { usd } from "../release";

const [wallet, portal, merged] = git.merge.branches.slice(1);
const checkpoint = candidate.waves.find((w) => w.differences > 0)!;
const split = baseline[1];
export const chapters = [
  {
    id: "present",
    title: "Two approvals.",
    accent: "One overpayment.",
    label: "The decision",
    copy: "Both requests succeeded. On one $100 payment the wallet and portal together returned $110. Would your tests have stopped the release?",
  },
  {
    id: "present-merge",
    title: "Both branches",
    accent: "passed alone.",
    label: "Git history",
    copy: "Each channel worked against a fresh payment. A controlled merge turned on both flags. The risk lives in the interaction.",
  },
  {
    id: "present-rule",
    title: "The test that",
    accent: "changed the verdict.",
    label: "The missing assertion",
    copy: "A successful HTTP response says nothing about the remaining balance. Add all credits for one payment, including concurrent requests.",
  },
  {
    id: "present-impact",
    title: "99.9% matched.",
    accent: "Every race failed.",
    label: "Customer impact",
    copy: "The smallest rollout contained no concurrent orders. At full exposure, rolling back the release still leaves ten credits to correct.",
  },
  {
    id: "present-compare",
    title: "A fix can stop",
    accent: "too much.",
    label: "Compare the repairs",
    copy: "A blanket rejection stops the excess credit. It also refuses a valid $40 refund. Check the expected postings in both directions.",
  },
  {
    id: "present-repair",
    title: "Hold the release.",
    accent: "Verify the repair.",
    label: "The evidence",
    copy: "Recheck the remaining balance at the moment each credit posts. Run all three controls before sharing the decision. The original candidate stays blocked.",
  },
];
const span = 30_000;
const clock = (seconds: number) =>
  Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
function Visual({ i }: { i: number }) {
  if (i === 0)
    return (
      <>
        <div className="sp-label">Order {trace.id} · Posted credits</div>
        <div className="sp-large">{usd(merged.actual)}</div>
        <div className="sp-balance" aria-hidden="true">
          <i />
          <i />
          <b />
        </div>
        <div className="sp-readout">
          <span>Wallet · {usd(wallet.actual)}</span>
          <span>Portal · {usd(portal.actual)}</span>
        </div>
        <div className="sp-row">
          <span>Payment limit</span>
          <b>{usd(trace.original)}</b>
        </div>
        <div className="sp-row sp-warning">
          <ShieldAlert />
          Excess<b>+{usd(merged.actual - trace.original)}</b>
        </div>
      </>
    );
  if (i === 1)
    return (
      <>
        <div className="sp-label">Controlled Git experiment</div>
        {git.merge.branches.slice(1).map((b) => (
          <div className="sp-row" key={b.name}>
            {b.name === "merged" ? <GitMerge /> : <GitBranch />}
            <span>
              {b.name}
              <small>{b.commit.slice(0, 7)}</small>
            </span>
            <b>{usd(b.actual)}</b>
            <strong className={b.status === "PASS" ? "" : "sp-warning"}>
              {b.status}
            </strong>
          </div>
        ))}
      </>
    );
  if (i === 2)
    return (
      <>
        <div className="sp-label">Recorded assertion experiment</div>
        {probes.slice(0, 3).map((p) => (
          <div className="sp-row" key={p}>
            <Check />
            <span>{p}</span>
            <b>Pass</b>
          </div>
        ))}
        <div className="sp-row sp-warning">
          <ShieldAlert />
          <span>
            Total credits
            <small>
              {usd(merged.actual)} &gt; {usd(trace.original)}
            </small>
          </span>
          <b>Fail</b>
        </div>
      </>
    );
  if (i === 3)
    return (
      <>
        <div className="sp-label">
          Recorded rollout · {count(full.exposed)} orders
        </div>
        <div className="sp-chart">
          {candidate.waves.map((w) => (
            <div key={w.percent}>
              <b>{w.differences}</b>
              <i
                style={{ height: 4 + (92 * w.differences) / full.differences }}
              />
              <span>{w.percent}%</span>
            </div>
          ))}
        </div>
        <div className="sp-readout">Affected orders by exposure</div>
        <div className="sp-row">
          First failure
          <b>
            {checkpoint.percent}% · Order {trace.id}
          </b>
        </div>
        <div className="sp-row sp-warning">
          After rollback<b>{usd(candidate.rollbackRemaining)}</b>
        </div>
      </>
    );
  if (i === 4)
    return (
      <>
        <div className="sp-label">
          Valid split · {split.input.requests.map(usd).join(" + ")}
        </div>
        {policies.map((p) => (
          <div className="sp-row" key={p.name}>
            <span>
              {p.name}
              <small>{p.matched}/3 controls matched</small>
            </span>
            <b className={p.results[1].match ? "" : "sp-warning"}>
              {usd(sum(p.results[1].posted))}
            </b>
          </div>
        ))}
        <div className="sp-readout">
          Middle policy simulated · others recorded
        </div>
      </>
    );
  return (
    <>
      <div className="sp-label">Recorded controls · Expected → Repaired</div>
      {baseline.map((r) => (
        <div className="sp-row" key={r.case}>
          <Check />
          <span>
            {r.input.requests.map(usd).join(" + ")}
            <small>Expected {usd(sum(r.expected))}</small>
          </span>
          <b>{usd(sum(r.repair))}</b>
        </div>
      ))}
      <div className="sp-readout">Run the live checks in the dashboard.</div>
    </>
  );
}

type Props = {
  initial: number;
  move: (index: number) => void;
  exit: () => void;
  openRepair: () => void;
};
export function Presentation({ initial, move, exit, openRepair }: Props) {
  const [paused, pause] = useState(false),
    [elapsed, update] = useState(0);
  const [hidden, hide] = useState(false);
  const chapter = chapters[initial],
    last = chapters.length - 1;
  const done = initial === last && elapsed >= span;
  const at = initial * span + elapsed;
  function slide(i: number) {
    update(0);
    move(Math.max(0, Math.min(last, i)));
  }
  function restart() {
    pause(false);
    slide(0);
  }
  function toggle() {
    if (done) restart();
    else pause((p) => !p);
  }
  useEffect(() => {
    const sync = () => hide(document.hidden);
    sync();
    document.addEventListener("visibilitychange", sync);
    return () => document.removeEventListener("visibilitychange", sync);
  }, []);
  useEffect(() => {
    if (paused || hidden || done) return;
    let lastTick = performance.now();
    const timer = setInterval(() => {
      const now = performance.now(),
        dt = now - lastTick;
      lastTick = now;
      update((t) => Math.min(t + dt, span));
    }, 200);
    return () => clearInterval(timer);
  }, [paused, hidden, initial, done]);
  useEffect(() => {
    if (elapsed >= span && !done && !paused && !hidden) slide(initial + 1);
  });
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (
        event.altKey ||
        event.ctrlKey ||
        event.metaKey ||
        event.shiftKey ||
        event.defaultPrevented
      )
        return;
      if (event.key === "Escape") exit();
      else if (event.key === "ArrowRight" && initial < last) slide(initial + 1);
      else if (event.key === "ArrowLeft" && initial > 0) slide(initial - 1);
      else if (event.key === "Home") slide(0);
      else if (event.key === "End") slide(last);
      else if (
        event.key === " " &&
        !(event.target instanceof HTMLButtonElement)
      )
        toggle();
      else return;
      event.preventDefault();
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  });
  return (
    <>
      <div className="sp-head">
        <div className="sp-word">
          <img src="/icon.svg" width={32} height={32} alt="" />
          Release Intelligence
        </div>
        <div className="sp-head-actions">
          <button onClick={restart}>
            <RotateCcw />
            Restart tour
          </button>
          <button onClick={exit}>
            <X />
            Exit
          </button>
        </div>
      </div>
      <div className="sp-body" key={initial}>
        <section>
          <div className="sp-label">
            0{initial + 1} / 06 &nbsp; · &nbsp; {chapter.label}
          </div>
          <h1 tabIndex={-1}>
            {chapter.title}
            <br />
            <span>{chapter.accent}</span>
          </h1>
          <p>{chapter.copy}</p>
          {initial === last && (
            <button className="sp-main" onClick={openRepair}>
              Open live verification
              <ArrowRight />
            </button>
          )}
        </section>
        <div className="sp-panel">
          <Visual i={initial} />
        </div>
      </div>
      <div className="sp-bottom">
        <div className="sp-line">
          <span aria-live="polite">
            {done ? "Tour complete" : chapter.label} · {initial + 1} of 6
          </span>
          <span role="timer">{clock(Math.floor(at / 1000))} / 3:00</span>
        </div>
        <div
          className="sp-track"
          role="progressbar"
          aria-label="Tour progress"
          aria-valuemax={180}
          aria-valuenow={Math.floor(at / 1000)}
        >
          {chapters.map((c, i) => (
            <div key={c.id}>
              <i
                style={{
                  width:
                    (i < initial
                      ? 100
                      : i === initial
                        ? (elapsed / span) * 100
                        : 0) + "%",
                }}
              />
            </div>
          ))}
        </div>
        <div className="sp-line">
          <span className="sp-note">
            Synthetic evidence · ← → Navigate · Space Play / pause · Esc Exit
          </span>
          <div className="sp-buttons">
            <button
              disabled={initial === 0}
              onClick={() => slide(initial - 1)}
              aria-label="Previous scene"
            >
              <ArrowLeft />
            </button>
            <button onClick={toggle} className="sp-main">
              {done || paused ? <Play /> : <Pause />}
              {done ? "Replay" : paused ? "Resume" : "Pause"}
            </button>
            <button
              disabled={initial === last}
              onClick={() => slide(initial + 1)}
              aria-label="Next scene"
            >
              <ArrowRight />
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
