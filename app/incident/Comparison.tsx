import { useState } from "react";
import {
  candidate,
  trace,
  credits,
  usd,
  count,
  warning,
  full,
  repaired,
  type Decision,
  consequence,
  impact,
  originalPicks,
  detects,
  probes,
} from "./model";

export function Receipt({ fixed = false }: { fixed?: boolean }) {
  const build = fixed ? trace.repair : trace.candidate;
  const remaining = trace.original - credits(build);
  // A rejected request occupies no position in the ordered credit list.
  const postings = build.statuses.map((status, i) =>
    status === 200
      ? build.postings[
          build.statuses.slice(0, i).filter((s) => s === 200).length
        ]
      : 0,
  );
  return (
    <div className="ir-slip">
      <div className="ir-line">
        <b>Order {trace.id}</b>
        <span>{fixed ? "After repair" : "Candidate"}</span>
      </div>
      <div className="ir-line">
        <span>Payment captured</span>
        <b>{usd(trace.original)}</b>
      </div>
      {postings.map((value, i) => (
        <div key={i} className="ir-line">
          <span>
            Refund {i ? "B" : "A"} · HTTP {build.statuses[i]}
          </span>
          <b>{usd(value)}</b>
        </div>
      ))}
      <div className="ir-line ir-sum">
        <span>Credited</span>
        <strong>{usd(credits(build))}</strong>
      </div>
      <p className={remaining < 0 ? "ir-bad" : "ir-good"}>
        {remaining < 0
          ? "Limit exceeded by " + usd(-remaining)
          : "Second request declined · " + usd(remaining) + " available"}
      </p>
    </div>
  );
}

export function Comparison() {
  return (
    <div
      className="ir-pair"
      role="group"
      aria-label="Compare candidate and repair"
    >
      <Receipt />
      <Receipt fixed />
      <div className="ir-note">
        <b>Independent oracle · order {trace.id}</b>
        <p>
          Expected HTTP {trace.oracle.statuses.join(" → ")}. Only{" "}
          {usd(credits(trace.oracle))} should post. Both builds receive the same
          two requests in the same order.
        </p>
      </div>
    </div>
  );
}

export function Timeline({
  decision,
  step,
}: {
  decision: Decision;
  step: number;
}) {
  const [active, inspect] = useState([0, 1, 3, 4][step]);
  const chosen = consequence(decision)!;
  const entries = [
    [
      "Checks",
      "Before rollout",
      "Three passing checks",
      originalPicks.map((i) => probes[i]).join(", ") +
        ". " +
        (detects(originalPicks)
          ? "The suite detects the race."
          : "None tests concurrent requests."),
    ],
    [
      "Overlap",
      "Order " + trace.id,
      usd(credits(trace.candidate)) + " credited",
      "The second worker approved " +
        usd(trace.requests[1]) +
        " against a stale balance. The payment limit was " +
        usd(trace.original) +
        ".",
    ],
    [
      "Warning",
      warning.percent + "% wave",
      warning.action + " at order " + candidate.firstDivergence,
      count(warning.exposed) +
        " orders reached this checkpoint. The first excess credit was " +
        usd(warning.delta) +
        ". The 1% aggregate alarm never fired.",
    ],
    [
      "Repair",
      "Full replay",
      full.differences + " → " + repaired.differences + " differences",
      "The repaired version matched the independent oracle on " +
        count(repaired.exposed) +
        " orders. Replaying new code cannot reverse an earlier credit.",
    ],
    ["Recovery", "Your decision", decision, impact(chosen)],
  ];
  const [, label, title, description] = entries[active];
  return (
    <section className="ir-panel ir-plan" aria-label="Release timeline">
      <h2>Release timeline</h2>
      <p>
        Inspect the synthetic replay from the original checks to the outcome of
        your decision. Exploring a checkpoint leaves your choice unchanged.
      </p>
      <ol className="ir-history">
        {entries.map(([name], i) => (
          <li key={name}>
            <button aria-pressed={active === i} onClick={() => inspect(i)}>
              <span>0{i + 1}</span> {name}
            </button>
          </li>
        ))}
      </ol>
      <div className="ir-note" aria-live="polite">
        <div className="ir-tag">{label}</div>
        <h3>{title}</h3>
        <p>{description}</p>
      </div>
    </section>
  );
}
