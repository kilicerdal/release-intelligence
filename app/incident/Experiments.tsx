import { useState } from "react";
import { candidate, repair, challenge, usd } from "./model";
export function Canary() {
  const [index, change] = useState(5),
    [fixed, toggle] = useState(false),
    [recovered, restore] = useState(false);
  const replay = fixed ? repair : candidate,
    wave = replay.waves[index];
  const rows = replay.incidents.filter((x) => x.id <= wave.exposed);
  return (
    <section className="ir-panel">
      <div className="ir-tag">
        Shadow traffic · paired with the stable version
      </div>
      <h1>
        {wave.differences
          ? "A small group took all the risk."
          : wave.action === "Observe"
            ? "One group is still untested."
            : "The repair matched the reference."}
      </h1>
      <p>
        Compare identical requests at each cumulative rollout stage. One
        difference pauses the recommendation. Later stages remain available for
        simulation.
      </p>
      <div className="ir-actions">
        {replay.waves.map((w, i) => (
          <button
            key={i}
            onClick={() => {
              change(i);
              restore(false);
            }}
            aria-pressed={index === i}
          >
            {w.percent}%
          </button>
        ))}
        <button
          aria-pressed={fixed}
          onClick={() => {
            toggle(!fixed);
            restore(false);
          }}
        >
          {fixed ? "View candidate" : "View repair"}
        </button>
      </div>
      <div className="ir-metrics" aria-live="polite">
        <div>
          <span>Matched orders</span>
          <strong>
            {((1 - wave.differences / wave.exposed) * 100).toFixed(1)}%
          </strong>
        </div>
        <div>
          <span>Differences</span>
          <strong>
            {wave.differences} / {wave.exposed.toLocaleString("en-US")}
          </strong>
        </div>
        <div>
          <span>Excess credit</span>
          <strong>{usd(wave.delta)}</strong>
        </div>
        <div>
          <span>Recommendation</span>
          <strong>{wave.action}</strong>
        </div>
      </div>
      {wave.cohorts.map((c) => (
        <div key={c.name} className="ir-cohort">
          <div className="ir-line">
            <b>{c.name}</b>
            <span>
              {c.exposed
                ? c.divergent +
                  " / " +
                  c.exposed.toLocaleString("en-US") +
                  " divergent"
                : "No exposure"}
            </span>
          </div>
          <div className="ir-bar">
            <div
              style={{ width: (100 * c.divergent) / (c.exposed || 1) + "%" }}
            />
          </div>
        </div>
      ))}
      <div className="ir-note">
        <b>
          {rows.length
            ? "First warning at order " + rows[0].id
            : "No divergence in this sample"}
        </b>
        <p>
          The 1% aggregate alarm never fires. The first affected order is enough
          to pause the rollout.
        </p>
      </div>
      {rows.length > 0 && (
        <>
          <details>
            <summary>Inspect {rows.length} affected orders</summary>
            {rows.map((r) => (
              <div key={r.id} className="ir-line">
                <span>
                  Order {r.id} · {r.actual.join(" / ")} vs{" "}
                  {r.baseline.join(" / ")}
                </span>
                <b>+{usd(r.centDelta)}</b>
              </div>
            ))}
          </details>
          <button onClick={() => restore(!recovered)}>
            {recovered
              ? "Undo simulated correction"
              : "Roll back and reconcile"}
          </button>
          <p role="status">
            {recovered
              ? rows.length +
                " corrections · $0.00 residual · no duplicate corrections"
              : usd(wave.delta) + " remains after rollback alone."}
          </p>
        </>
      )}
    </section>
  );
}
export function Blind() {
  const [deck, deal] = useState<number[]>([]),
    [answers, answer] = useState<boolean[]>([]);
  function start() {
    const list = challenge.map((_, i) => i);
    for (let n = list.length - 1; n > 0; n--) {
      const j = Math.floor(Math.random() * (n + 1));
      [list[n], list[j]] = [list[j], list[n]];
    }
    deal(list);
    answer([]);
  }
  const row = challenge[deck[answers.length]],
    score = answers.filter((v, i) => challenge[deck[i]].correct === v).length;
  return (
    <section className="ir-panel">
      <div className="ir-tag">
        Eight synthetic cases · answers locked on selection
      </div>
      <h1>
        {row
          ? "Would you accept this result?"
          : deck.length
            ? "Your score · " + score + " / 8"
            : "Spot the faulty refund."}
      </h1>
      {row ? (
        <>
          <p role="status">
            Round {answers.length + 1} of 8. The first request posts first. A
            refund above the remaining balance must be declined.
          </p>
          <div className="ir-metrics">
            <div>
              <span>Payment</span>
              <strong>{usd(row.original)}</strong>
            </div>
            {row.requests.map((v, i) => (
              <div key={i}>
                <span>
                  Request {i + 1} · HTTP {row.statuses[i]}
                </span>
                <strong>{usd(v)}</strong>
              </div>
            ))}
            <div>
              <span>Posted</span>
              <strong>{usd(row.posted)}</strong>
            </div>
          </div>
          <div className="ir-actions">
            {[true, false].map((v) => (
              <button key={String(v)} onClick={() => answer([...answers, v])}>
                {v ? "Accept result" : "Flag defect"}
              </button>
            ))}
          </div>
        </>
      ) : (
        <>
          <p>
            The build name and expected answers stay hidden until the last
            round. Practice only. No scores leave this browser.
          </p>
          {answers.map((v, i) => {
            const c = challenge[deck[i]];
            return (
              <div key={i} className="ir-line">
                <span>
                  Round {i + 1} · {usd(c.original)} · expected{" "}
                  {c.expected.join("/")} · observed {c.statuses.join("/")}
                </span>
                <b>{c.correct === v ? "Correct" : "Missed"}</b>
              </div>
            );
          })}
          <button className="ir-primary" onClick={start}>
            {deck.length ? "Shuffle again" : "Start blind test"}
          </button>
        </>
      )}
    </section>
  );
}
