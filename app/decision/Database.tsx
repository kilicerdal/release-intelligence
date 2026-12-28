import { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  Database as DatabaseIcon,
  Download,
  LockKeyhole,
  Play,
  ShieldAlert,
} from "lucide-react";
import { save } from "../incident/model";
import { usd } from "../release";
import {
  examples,
  leaders,
  portal,
  wallet,
  verifyTrials,
  type Report,
  type Trial,
} from "./trial-report";
import { buildTrialReport } from "./review";
import { Race14 } from "./Race14";
import "./refunds.css";
import "./race14.css";

async function collect(signal: AbortSignal) {
  for (const delay of [0, 250, 700]) {
    if (delay) await new Promise<void>((done) => setTimeout(done, delay));
    signal.throwIfAborted();
    const response = await fetch("/api/field/refunds", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
      signal,
    });
    if (response.status === 429) continue;
    if (response.status === 401 || response.status === 403)
      throw Error("reviewer");
    if (!response.ok) throw Error("unavailable");
    const data: Report = await response.json();
    if (!verifyTrials(data)) throw Error("incomplete");
    return data;
  }
  throw Error("busy");
}

function Outcome({ trial }: { trial: Trial }) {
  const [first, second] = trial.attempts;
  const guarded = trial.policy === "guarded",
    over = trial.remaining < 0;
  return (
    <section className="dc-card rfdb-result">
      <span className="dc-kicker">
        {guarded ? "Guarded update" : "Original candidate"}
      </span>
      <h3>
        {usd(trial.total)} <span>posted</span>
      </h3>
      <strong className={over ? "dc-bad" : "dc-good"}>
        {over ? <ShieldAlert /> : <CheckCircle2 />}
        {over
          ? usd(-trial.remaining) + " over the limit"
          : "Matches the expected credits"}
      </strong>
      <div className="dc-line">
        <b>1 · {first.channel}</b>
        <span>{usd(first.posted)} posted</span>
      </div>
      <div className="dc-line">
        <b>2 · {second.channel}</b>
        <span>
          {second.posted ? usd(second.posted) + " posted" : "Declined in full"}
        </span>
      </div>
      <div className="dc-line">
        <b>Remaining balance</b>
        <span>{usd(trial.remaining)}</span>
      </div>
      <div className="rfdb-lock">
        <LockKeyhole /> Wait confirmed · Second update took{" "}
        {(trial.secondUpdateMicros / 1000).toFixed(3)} ms
      </div>
    </section>
  );
}

function Order({
  first,
  second,
  recorded,
}: {
  first: string;
  second: string;
  recorded: boolean;
}) {
  return (
    <section className="dc-card dc-deep rfdb-order">
      <div className="dc-row">
        <h2>{recorded ? "Observed sequence" : "Planned sequence"}</h2>
        <span>READ COMMITTED · Two sessions</span>
      </div>
      <ol>
        <li>
          <b>01 · Both read</b>
          <span>Each sees $100.00 available.</span>
        </li>
        <li>
          <b>02 · {first} writes</b>
          <span>The first update locks order 240.</span>
        </li>
        <li>
          <b>03 · {second} waits</b>
          <span>PostgreSQL identifies the blocker.</span>
        </li>
        <li>
          <b>04 · Commits</b>
          <span>
            {first} commits first. {second} finishes second.
          </span>
        </li>
      </ol>
    </section>
  );
}

function DownloadTrials({
  report,
  lead,
  example,
}: {
  report: Report;
  lead: number;
  example: number;
}) {
  const [contents, setContents] = useState<string | null>(null);
  useEffect(() => {
    let current = true;
    buildTrialReport(report, example, lead).then(
      (data) => {
        if (current) setContents(JSON.stringify(data, null, 2) + "\n");
      },
      () => {
        if (current) setContents("");
      },
    );
    return () => {
      current = false;
    };
  }, [report, example, lead]);
  if (contents === null) return <span role="status">Checking the report…</span>;
  if (!contents)
    return <span role="alert">The report could not be verified.</span>;
  return (
    <button
      className="sc-slim"
      onClick={() => save("PAYMENT-482-postgres.json", contents)}
    >
      <Download /> Save all trials
    </button>
  );
}

export function Database() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, warn] = useState("");
  const [pending, wait] = useState(false);
  const [example, select] = useState(0);
  const [lead, choose] = useState(0);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  async function run() {
    if (active.current) return;
    const control = new AbortController();
    active.current = control;
    const timeout = setTimeout(() => control.abort(), 20000);
    setReport(null);
    warn("");
    wait(true);
    try {
      const result = await collect(control.signal);
      control.signal.throwIfAborted();
      setReport(result);
    } catch (e) {
      const message = e instanceof Error ? e.message : "";
      warn(
        message === "reviewer"
          ? "Reviewer access is required to run these database trials."
          : message === "busy"
            ? "Both replay slots are occupied. Try again shortly."
            : message === "incomplete"
              ? "The trial evidence is incomplete or inconsistent. Run all twelve trials again."
              : "The database trials could not finish. Check the local PostgreSQL service and the demo connection, then retry.",
      );
    } finally {
      clearTimeout(timeout);
      active.current = null;
      wait(false);
    }
  }
  const start = example * 4 + lead * 2;
  const pair = report?.trials.slice(start, start + 2);
  const view = pair?.[0];
  const violations = report?.trials.filter(
    (trial) => trial.policy === "candidate" && trial.remaining < 0,
  ).length;
  const order = (
    <Order
      first={leaders[lead]}
      second={leaders[1 - lead]}
      recorded={!!report}
    />
  );
  return (
    <>
      <section className="sc-lead">
        <div>
          <span className="dc-kicker">PostgreSQL · Synthetic order 240</span>
          <h2>Can two refunds wait their turn and still overpay?</h2>
          <p>
            Try three request pairs in both orders, with and without the balance
            guard. Each trial uses two real database sessions in a disposable
            schema.
          </p>
          <button
            className="rfdb-jump"
            type="button"
            onClick={() => document.getElementById("race14-heading")?.focus()}
          >
            Step through a refund race or deadlock ↓
          </button>
        </div>
        <button onClick={() => void run()} disabled={pending}>
          {pending ? <DatabaseIcon /> : <Play />}
          {pending ? "Running trials…" : report ? "Run again" : "Run 12 trials"}
        </button>
      </section>

      {error && (
        <div role="alert" className="dc-card">
          {error}
        </div>
      )}
      <div className="rfdb-tools">
        <div role="group" aria-label="Refund pair">
          {examples.map((name, i) => (
            <button
              key={name}
              aria-pressed={i === example}
              onClick={() => select(i)}
            >
              {name}
              <span>$60.00 + {usd(portal[i])}</span>
            </button>
          ))}
        </div>
        <div role="group" aria-label="First writer">
          {leaders.map((name, i) => (
            <button
              key={name}
              aria-pressed={i === lead}
              onClick={() => choose(i)}
            >
              {name} first<span>{usd(i ? portal[example] : wallet)}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="dc-row rfdb-status">
        <strong role="status">
          {pending
            ? "Checking committed receipts…"
            : report
              ? "12 / 12 trials verified"
              : error
                ? "No verified results"
                : "Ready to run"}
        </strong>
        {report && (
          <span className="rfdb-score">
            Candidate exceeded the limit in {violations} of 6 schedules. The
            guard matched all 6.
          </span>
        )}
        {report ? (
          <DownloadTrials
            key={start}
            report={report}
            example={example}
            lead={lead}
          />
        ) : (
          <span>Local only · No customer records used</span>
        )}
      </div>

      {!report && order}
      {pair && view ? (
        <div aria-live="polite" className="rfdb-results">
          <div className="rfdb-row">
            {pair.map((trial) => (
              <Outcome key={trial.policy} trial={trial} />
            ))}
          </div>
          <div className="rfdb-insight">
            <strong>
              Expected credits · {view.expected.map(usd).join(" + ")}
            </strong>
            <span>
              {view.remaining < 0
                ? "In both trials the second writer waited. Only the guarded policy checked the new balance and declined the second request."
                : "Both versions paid exactly $100.00. A blanket rejection would withhold a legitimate second credit."}
            </span>
          </div>
        </div>
      ) : (
        <section className="dc-card">
          <span className="dc-kicker">What to watch</span>
          <h2>One payment, two views of the balance.</h2>
          <p>
            Waiting alone cannot fix a decision made against the opening
            balance. Look for a second affordability check inside the update.
            Then reverse the order and see which refund posts.
          </p>
        </section>
      )}
      {report && order}
      <details className="dc-card rfdb-method">
        <summary>Inspect the SQL and how waits are measured</summary>
        <p>
          Both sessions read the opening $100 before either update. The
          candidate checks that stale amount in application code, then deducts
          unconditionally.
        </p>
        <pre>
          UPDATE payment SET remaining = remaining - $1{"\n"}WHERE id = 240
          RETURNING remaining
        </pre>
        <p>
          The repair evaluates the remaining balance inside the update. When the
          row becomes available, PostgreSQL checks the condition again. If no
          row qualifies, the request posts nothing.
        </p>
        <pre>
          UPDATE payment SET remaining = remaining - $1{"\n"}WHERE id = 240 AND
          remaining &gt;= $1{"\n"}RETURNING remaining
        </pre>
        <p>
          We require <code>pg_blocking_pids</code> to identify the first writer
          before it commits. The second update time includes the client round
          trip, lock wait and scheduling. It is not a performance benchmark.
        </p>
        <p>
          Each trial verifies the journal and balance after both commits.
          Results describe these controlled schedules only. The repair screen
          runs a separate Python comparison. These trials do not approve a
          deployment.
        </p>
      </details>
      <Race14 />
    </>
  );
}
