import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Pause, Play, RotateCcw } from "lucide-react";
import { Attribution } from "../app/challenge/Attribution";
import { case14 } from "../app/challenge/evidence14";

const { runs, proof, weak, strength } = case14;
const [, green, , failed, repair] = runs;
const { sweep } = strength;
const scenes = [
  {
    label: "Risk",
    title: "Two tests passed. One price was missing.",
    text: "A retailer promises a 10% rebate and rounds half a cent up. I built Release Intelligence to check whether a green build actually tested that promise.",
    heading: "Original checks",
    rows: [
      ["$1.04", "Passed"],
      ["$1.05", "Untested"],
      ["$1.06", "Passed"],
    ],
    result: green.passed + " passed · CLI " + green.decision,
  },
  {
    label: "Test",
    title: "A third passing test still missed the bug.",
    text: "At $1.05 the rebate is 10.5¢. My first experiment printed the result. I then added one assertion against the contract and reran the same code.",
    heading: "Same Java revision · " + failed.revision.slice(0, 8),
    rows: [
      ["Print only", weak.passed + " of 3 passed"],
      ["Check the amount", failed.failed + " failed"],
      ["Customer received", proof.actual + "¢ of " + proof.expected + "¢"],
    ],
    result:
      "Shortfall · " + (Number(proof.expected) - Number(proof.actual)) + "¢",
  },
  {
    label: "Repair",
    title: "How often did the rule fail?",
    text: "I checked every whole-cent purchase from $0 through $100 against an independent calculation. Restoring half-up rounding fixed every mismatch in that range.",
    heading: "Incorrect rebates",
    rows: [
      ["Original", sweep.baseline],
      ["Proposed change", sweep.candidate],
      ["Repair", sweep.repair],
    ],
    result: sweep.observations.toLocaleString("en-US") + " amounts per build",
  },
  {
    label: "Call",
    title: "Block the change. Review the repair.",
    text: "I would hold the first build for a missing check and block the proven underpayment. Before approving the repair, I would verify who ran the tests and which build they covered.",
    heading: "Reviewer’s checklist",
    rows: [
      ["Required assertion", "Present"],
      ["Repaired build", repair.passed + " of 3 passed"],
      ["Evidence origin", "Verify"],
    ],
    result: "Release check · Review · exit " + repair.gateExit,
  },
] as const;

const duration = 60;
const interval = duration / scenes.length;

export function Executive() {
  const [elapsed, seek] = useState(0);
  const [playing, play] = useState(false);
  const finished = elapsed === duration;
  const index = Math.min(Math.floor(elapsed / interval), scenes.length - 1);
  const scene = scenes[index];
  useEffect(() => {
    if (!playing || finished) return;
    const timer = window.setInterval(
      () => seek((s) => Math.min(duration, s + 1)),
      1000,
    );
    const pauseHidden = () => {
      if (document.hidden) play(false);
    };
    document.addEventListener("visibilitychange", pauseHidden);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", pauseHidden);
    };
  }, [playing, finished]);
  function move(i: number) {
    play(false);
    seek(i * interval);
  }

  return (
    <main
      className="ir px sx sx-executive"
      data-exercise="one-minute"
      aria-labelledby="brief-title"
      tabIndex={-1}
    >
      <div className="sx-bar sx-intro">
        <a href="#home">
          <ArrowLeft aria-hidden="true" size={17} /> All cases
        </a>
        <Attribution />
      </div>
      <div className="ir-tag">60-second tour · Synthetic Java case</div>
      <h1 id="brief-title">The one-cent release decision</h1>
      <div className="sx-timeline" role="group" aria-label="Choose a scene">
        {scenes.map(({ label }, i) => (
          <button
            key={label}
            onClick={() => move(i)}
            aria-pressed={i === index}
          >
            {i + 1} · {label}
            <progress
              aria-hidden="true"
              max={interval}
              value={Math.min(interval, Math.max(elapsed - i * interval, 0))}
            />
          </button>
        ))}
      </div>
      <div className="sx-bar sx-controls">
        <div className="sx-actions">
          <button
            className="ir-primary"
            onClick={() => {
              if (finished) seek(0);
              play(finished || !playing);
            }}
          >
            {finished ? (
              <RotateCcw aria-hidden="true" />
            ) : playing ? (
              <Pause aria-hidden="true" />
            ) : (
              <Play aria-hidden="true" />
            )}
            {finished
              ? "Replay tour"
              : playing
                ? "Pause tour"
                : elapsed
                  ? "Resume tour"
                  : "Play tour"}
          </button>
          <span aria-hidden="true">
            {Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, "0")} /
            1:00
          </span>
        </div>
        <button onClick={() => move((index + 1) % scenes.length)}>
          {index === scenes.length - 1 ? "Start over" : "Next scene"}
          <ArrowRight aria-hidden="true" />
        </button>
      </div>
      <section className="sx-reel sx-ink" aria-live="polite" aria-atomic="true">
        <div>
          <div className="ir-tag">
            Scene {index + 1} of {scenes.length} · {scene.label}
          </div>
          <h2>{scene.title}</h2>
          <p>{scene.text}</p>
        </div>
        <div className="sx-ticket">
          <h3>{scene.heading}</h3>
          <dl>
            {scene.rows.map(([name, amount]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{amount}</dd>
              </div>
            ))}
          </dl>
          <b>{scene.result}</b>
        </div>
      </section>
      <div className="sx-actions sx-follow">
        <a href="#evidence-build">
          Inspect the three builds <ArrowRight size={16} aria-hidden="true" />
        </a>
        <a href="#case-review">
          Take the five-minute challenge{" "}
          <ArrowRight size={16} aria-hidden="true" />
        </a>
        <a href="#engineering">
          Explore the engineering evidence{" "}
          <ArrowRight size={16} aria-hidden="true" />
        </a>
      </div>
    </main>
  );
}
