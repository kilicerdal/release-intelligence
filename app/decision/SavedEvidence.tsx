import { Database, GitCompareArrows, ShieldCheck } from "lucide-react";
import { candidate, usd } from "../incident/model";
import type { InvestigationFile, Stored, StoredTrials } from "./review";
import { leaders, portal, examples, type Trial } from "./trial-report";
import styles from "./saved-evidence.module.css";

export type Opened = { name: string; data: InvestigationFile };

function describe(trial: Trial) {
  const [a, b] = trial.attempts;
  return [a.channel, usd(a.requested), "→", b.channel, usd(b.requested)].join(
    " ",
  );
}

function focusOf(data: StoredTrials) {
  if (!data.focus) return null;
  const n = portal.indexOf(data.focus.portalRequest);
  const i = n * 4 + leaders.indexOf(data.focus.firstWriter) * 2;
  return {
    example: examples[n],
    original: data.report.trials[i],
    guarded: data.report.trials[i + 1],
  };
}

function label(trial: Trial) {
  return trial.policy === "guarded" ? "Guarded" : "Candidate";
}

export function SavedTrials({
  name,
  data,
}: {
  name: string;
  data: StoredTrials;
}) {
  const focus = focusOf(data);
  return (
    <>
      <div className="dc-grid">
        <section className="dc-card">
          <span className="dc-kicker">
            <Database />{" "}
            {data.checksum
              ? "Verified report"
              : "Earlier format · Limited evidence"}
          </span>
          <h2>Saved database trials</h2>
          <p className="rr-filename">
            <bdi>{name}</bdi>
          </p>
          <div className="dc-line">
            <b>Recorded waits</b>
            <strong>12 of 12</strong>
          </div>
          <div className="dc-line">
            <b>Candidate overpayments</b>
            <strong className="dc-bad">4 of 6</strong>
          </div>
          <div className="dc-line">
            <b>Guarded schedules matched</b>
            <strong className="dc-good">6 of 6</strong>
          </div>
          {focus ? (
            <>
              <h3>Saved selection · {focus.example}</h3>
              <p>{describe(focus.original)}</p>
              {[focus.original, focus.guarded].map((t) => (
                <div key={t.policy} className="dc-line">
                  <b>{label(t)}</b>
                  <span>
                    {usd(t.total)} posted · {usd(t.remaining)} left
                  </span>
                </div>
              ))}
            </>
          ) : (
            <p>
              Earlier reports did not record the selected schedule or a
              checksum.
            </p>
          )}
        </section>
        <section className="dc-card dc-deep">
          <span className="dc-kicker">
            <ShieldCheck /> Historical evidence
          </span>
          <h2>Two sessions, one payment</h2>
          <p>
            Both writers saw $100. The second waited in every saved trial. Only
            the guard rechecked the remaining balance before posting.
          </p>
          <p>
            Opening this report starts no database connection. Use Database
            trials to collect fresh evidence.
          </p>
          {data.checksum && (
            <details>
              <summary>Report checksum · SHA-256</summary>
              <code className="rr-hash">{data.checksum}</code>
            </details>
          )}
          <h3>Verify from the terminal</h3>
          <code className="rr-hash">
            python3 -m scripts.check_review PAYMENT-482-postgres.json
          </code>
          <p>
            The checker reconstructs the committed amounts and requires each
            recorded wait. It cannot authenticate the run or its timings.
          </p>
        </section>
      </div>
      <details className="dc-card">
        <summary>Inspect all 12 saved trials</summary>
        <p>
          Each row records a wait. The second update time includes scheduling
          and the client round trip.
        </p>
        <ol className={styles.trials}>
          {data.report.trials.map((t, i) => (
            <li key={i}>
              <strong>
                {i + 1} · {label(t)}
              </strong>
              <span>{describe(t)}</span>
              <span>
                {t.attempts.map((a) => usd(a.posted)).join(" + ")} posted
              </span>
              <span className={t.remaining < 0 ? "dc-bad" : ""}>
                {usd(t.remaining)} left
              </span>
              <span>
                {t.secondUpdateMicros.toLocaleString("en-US")} µs · Wait
                recorded
              </span>
            </li>
          ))}
        </ol>
      </details>
    </>
  );
}

type Details = Record<string, string>;

function reviewFields(d: Stored): Details {
  const w = candidate.waves[d.wave];
  return {
    "Order comparison": d.selection
      ? d.selection.combined
        ? "Same order"
        : "Separate orders"
      : "Unknown",
    "Total credits": d.selection
      ? d.selection.total
        ? "Failed"
        : "Omitted"
      : "Unknown",
    Exposure: w.percent + "%",
    "Orders exposed": w.exposed.toLocaleString("en-US"),
    "Affected orders": String(w.differences),
    "Excess credits": usd(w.delta),
    Candidate: "Blocked",
    "Repair checks": "3 matched",
  };
}

function databaseFields(d: StoredTrials): Details {
  const f = focusOf(d);
  return {
    "Request pair": f?.example ?? "Unknown",
    "First writer": d.focus?.firstWriter ?? "Unknown",
    "Candidate posted": f ? usd(f.original.total) : "Unknown",
    "Guard posted": f ? usd(f.guarded.total) : "Unknown",
    "Guard balance": f ? usd(f.guarded.remaining) : "Unknown",
    "Recorded waits": "12 of 12",
    "Guard matches": "6 of 6",
  };
}

function Changes({
  a,
  b,
  first,
  second,
}: {
  a: Details;
  b: Details;
  first: string;
  second: string;
}) {
  return (
    <table className={styles.diff}>
      <thead>
        <tr>
          <th scope="col">Evidence</th>
          <th scope="col">
            First file<bdi>{first}</bdi>
          </th>
          <th scope="col">
            Second file<bdi>{second}</bdi>
          </th>
        </tr>
      </thead>
      <tbody>
        {Object.keys(a).map((k) => {
          const differs = a[k] !== b[k];
          return (
            <tr key={k} data-change={differs}>
              <th scope="row">
                {k}
                {differs && (
                  <small>
                    {[a[k], b[k]].includes("Unknown") ? "Missing" : "Changed"}
                  </small>
                )}
              </th>
              <td>{a[k]}</td>
              <td>{b[k]}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Decisions({ a, b }: { a: Stored; b: Stored }) {
  return (
    <>
      <p>
        Both files block the candidate. Git revisions, the order 240 trace and
        all three repair results match.
      </p>
      {a.wave !== b.wave && (
        <p>
          The exposure changed from {candidate.waves[a.wave].percent}% to{" "}
          {candidate.waves[b.wave].percent}%. These checkpoints measure
          different portions of the same rollout.
        </p>
      )}
      {!a.selection || !b.selection ? (
        <p>
          Earlier reviews left the order comparison and total check unknown.
          Missing values cannot establish a change.
        </p>
      ) : (
        <>
          {a.selection.total !== b.selection.total && (
            <p>
              The {b.selection.total ? "second" : "first"} review tested the
              combined credits and found a $10 overpayment. The other review
              skipped that assertion.
            </p>
          )}
          {a.selection.combined !== b.selection.combined && (
            <p>
              Only the same-order comparison makes both refunds draw on one
              payment. The saved trace still shows the same failing order.
            </p>
          )}
          {a.checksum === b.checksum && (
            <p>Both files contain the same selections and recorded outcomes.</p>
          )}
        </>
      )}
    </>
  );
}

function Schedules({ a, b }: { a: StoredTrials; b: StoredTrials }) {
  const durations = (d: StoredTrials) =>
    Object.fromEntries(
      d.report.trials.map((t, i) => [
        i + 1 + " · " + label(t) + " · " + describe(t),
        t.secondUpdateMicros.toLocaleString("en-US") + " µs",
      ]),
    );
  const count = a.report.trials.filter(
    (t, i) => t.secondUpdateMicros !== b.report.trials[i].secondUpdateMicros,
  ).length;
  return (
    <>
      <p>
        All 12 schedules have identical committed credits, balances and wait
        outcomes. The selected rows describe the schedules each reviewer was
        inspecting.
      </p>
      {(!a.focus || !b.focus) && (
        <p>Earlier reports left the selection unknown.</p>
      )}
      <details>
        <summary>{count} of 12 update times differ</summary>
        <p>
          Times include client and scheduling delays. They cannot establish a
          performance regression.
        </p>
        <Changes
          a={durations(a)}
          b={durations(b)}
          first="Second update"
          second="Second update"
        />
      </details>
    </>
  );
}

export function EvidenceChanges({
  first,
  second,
}: {
  first: Opened;
  second: Opened;
}) {
  const a = first.data,
    b = second.data;
  const fields = (d: InvestigationFile) =>
    d.kind === "decision" ? reviewFields(d) : databaseFields(d);
  return (
    <section
      aria-labelledby="evidence-changes"
      className={`dc-card ${styles.panel}`}
    >
      <span className="dc-kicker">
        <GitCompareArrows />{" "}
        {a.kind === "decision" ? "Saved decisions" : "Saved database trials"}
      </span>
      <h2 id="evidence-changes">Evidence changes</h2>
      {a.kind === "decision" && b.kind === "decision" && (
        <Decisions a={a} b={b} />
      )}
      <Changes
        a={fields(a)}
        b={fields(b)}
        first={first.name}
        second={second.name}
      />
      {a.kind === "database" && b.kind === "database" && (
        <Schedules a={a} b={b} />
      )}
      <details>
        <summary>Compare with Python</summary>
        <p>Replace the example names with the paths to the two saved files.</p>
        <code>
          python3 -m scripts.check_review first.json --compare second.json
        </code>
      </details>
    </section>
  );
}
