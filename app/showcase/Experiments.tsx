import { useState } from "react";
import {
  ArrowRight,
  Play,
  RotateCcw,
  Globe,
  Server,
  Database,
  FileSearch,
  Scale,
  Cpu,
} from "lucide-react";
import s from "./showcase.module.css";

type Stage = { name: string; detail: string; ms: number; trace: string };
type Run = {
  trace: string;
  status: string;
  stages: Stage[];
  case: string;
  revision: string;
  observed: {
    balance: number;
    debits: number;
    state: string;
    amount: number;
    calls: { status: number }[];
  };
};
type Sample = [string, number, number[], number, number, string];
type Round = {
  ticket: string;
  round: number;
  correct: number;
  packet: {
    registered: string[];
    sameRevision: boolean;
    rows: {
      case: string;
      required: Sample;
      observed: Sample;
      checked: string[];
      result: string;
    }[];
  };
};
type Grade = {
  expected: string;
  reason: string;
  correct: number;
  following: Round | null;
};
const cash = (value: number) => "$" + (value / 100).toFixed(2);

async function post<T>(operation: string, body: object): Promise<T> {
  const response = await fetch("/api/showcase/" + operation, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

const stages = [
  {
    title: "Browser",
    icon: Globe,
    detail: "Create a fresh interaction ID for this run.",
  },
  {
    title: "FastAPI",
    icon: Server,
    detail: "Validate the request and check the reviewer’s access.",
  },
  {
    title: "Replay worker",
    icon: Cpu,
    detail:
      "Execute ten payments through an isolated copy of the local bank API.",
  },
  {
    title: "PostgreSQL",
    icon: Database,
    detail: "Store the observations in a temporary table.",
  },
  {
    title: "Evidence collector",
    icon: FileSearch,
    detail: "Compare the read-back assertions with the worker’s evidence.",
  },
  {
    title: "Decision engine",
    icon: Scale,
    detail: "Check each obligation and produce an advisory verdict.",
  },
];
export function Trace() {
  const [variant, select] = useState("stable");
  const [state, set] = useState<"idle" | "busy" | "error" | "done">("idle");
  const [run, record] = useState<Run | null>(null);
  const [step, pick] = useState(0);
  async function execute() {
    set("busy");
    record(null);
    try {
      const started = performance.now();
      const interaction = crypto.randomUUID().replaceAll("-", "");
      const payload = { variant, interaction };
      const prepared = performance.now() - started;
      const result = await post<Run>("trace", payload);
      if (
        result.trace !== interaction ||
        result.stages.length !== 5 ||
        result.stages.some(
          (row, i) =>
            row.trace !== interaction || row.name !== stages[i + 1].title,
        )
      )
        throw Error("Trace mismatch");
      result.stages.unshift({
        name: "Browser",
        detail:
          "Prepared this request in the browser. End-to-end response time was " +
          (performance.now() - started).toFixed(1) +
          " ms, including network and connection setup.",
        trace: interaction,
        ms: prepared,
      });
      record(result);
      pick(5);
      set("done");
    } catch {
      set("error");
    }
  }
  return (
    <section className={s.panel}>
      <small>Architecture &nbsp; / &nbsp; Live local execution</small>
      <h1>Follow one payment through the system.</h1>
      <p>
        Run the registered suite, then inspect one retry inside it. Each stage
        carries the same trace ID. This sandbox uses a worker thread and a
        temporary PostgreSQL table.
      </p>
      <div className={s.controls}>
        <label>
          Provider
          <select
            value={variant}
            disabled={state === "busy"}
            onChange={(e) => {
              select(e.target.value);
              record(null);
              set("idle");
              pick(0);
            }}
          >
            <option value="original">Original defect</option>
            <option value="stable">Partial fix</option>
            <option value="repaired">Full repair</option>
          </select>
        </label>
        <button disabled={state === "busy"} onClick={execute}>
          <Play />
          {state === "busy" ? "Running…" : "Run trace"}
        </button>
      </div>
      {state === "error" && (
        <p role="alert">
          Couldn’t verify this trace. Check the local server, database and
          Northstar access, then retry.
        </p>
      )}
      <div className={s.pipeline} role="group" aria-label="Trace stages">
        {stages.map(({ icon: Icon, title }, i) => (
          <button key={title} aria-pressed={step === i} onClick={() => pick(i)}>
            <Icon />
            {title}
            <span>
              {run ? run.stages[i].ms.toFixed(3) + " ms" : "Stage 0" + (i + 1)}
            </span>
          </button>
        ))}
      </div>
      <div aria-live="polite" className={s.proof}>
        <small>
          {run ? run.status + " · " + run.case : "Preview · No trace yet"}
        </small>
        <h2>{stages[step].title}</h2>
        <p>{run ? run.stages[step].detail : stages[step].detail}</p>
        {run && (
          <>
            <div className={s.detail}>
              {[
                ["Amount", cash(run.observed.amount)],
                [
                  "Responses",
                  run.observed.calls.map((c) => c.status).join(" → "),
                ],
                ["Balance", cash(run.observed.balance)],
                ["Debits", run.observed.debits],
                ["State", run.observed.state],
              ].map(([k, v]) => (
                <div key={k}>
                  <small>{k}</small>
                  <b>{v}</b>
                </div>
              ))}
            </div>
            <p>
              Trace ID &nbsp; <code>{run.trace}</code>
            </p>
            <details>
              <summary>Inspect the captured payment</summary>
              <pre>
                {JSON.stringify(
                  { sourceRevision: run.revision, ...run.observed },
                  null,
                  2,
                )}
              </pre>
            </details>
          </>
        )}
      </div>
      <p className={s.caption}>
        Stage timings measure the named work only. No release records or
        approvals are written.
      </p>
    </section>
  );
}

function reading(sample: Sample) {
  const [scenario, amount, statuses, balance, debits, state] = sample;
  return (
    <span>
      {scenario} {cash(amount)} · {statuses.join(" → ")} · {cash(balance)} left
      · {debits} debit{debits === 1 ? "" : "s"} · {state}
    </span>
  );
}

export function Challenge() {
  const [round, deal] = useState<Round | null>(null);
  const [result, reveal] = useState<Grade | null>(null);
  const [answer, choose] = useState("");
  const [busy, wait] = useState(false);
  const [failed, fail] = useState(false);
  const packet = round?.packet;
  async function start() {
    wait(true);
    fail(false);
    reveal(null);
    deal(null);
    try {
      deal(await post<Round>("practice", {}));
    } catch {
      fail(true);
    } finally {
      wait(false);
    }
  }
  async function vote(choice: string) {
    if (!round || busy || result) return;
    wait(true);
    choose(choice);
    try {
      reveal(await post<Grade>("vote", { ticket: round.ticket, choice }));
    } catch {
      fail(true);
    } finally {
      wait(false);
    }
  }
  return (
    <section className={s.panel}>
      <small>
        Practice &nbsp; / &nbsp;{" "}
        {round
          ? "Round " + round.round + " of 3"
          : "Three randomized decisions"}
      </small>
      <h1>Would you release it?</h1>
      <p>
        Choose <b>Ready</b> only if all ten cases match, including balance,
        debit count and state. Missing tests, mismatches and failed checks{" "}
        <b>need review</b>. A duplicate identity or a different revision means{" "}
        <b>insufficient evidence</b>.
      </p>
      {failed && (
        <p role="alert">
          The session ended or the local service is unavailable. Start a new set
          when the server is ready.
        </p>
      )}
      {(!round || failed) && (
        <button disabled={busy} onClick={start}>
          Start practice <ArrowRight />
        </button>
      )}
      {round && packet && !failed && (
        <>
          <div className={s.proof}>
            <b>
              {packet.rows.length} observations ·{" "}
              {packet.sameRevision ? "Matching revision" : "Different revision"}
            </b>
            <details>
              <summary>Show registered cases</summary>
              <p>{packet.registered.join(" · ")}</p>
            </details>
            <div className={s.observations}>
              {packet.rows.map((r, i) => (
                <details key={i}>
                  <summary>
                    <b>{r.case}</b> {r.result} · {r.checked.length}/3 fields
                    checked
                  </summary>
                  <div>
                    <b>Expected </b>
                    {reading(r.required)}
                  </div>
                  <div>
                    <b>Observed </b>
                    {reading(r.observed)}
                  </div>
                  <p>Checked {r.checked.join(", ")}</p>
                </details>
              ))}
            </div>
          </div>
          <div className={s.controls}>
            {["Ready", "Needs review", "Insufficient evidence"].map(
              (choice) => (
                <button
                  key={choice}
                  disabled={busy || !!result}
                  onClick={() => vote(choice)}
                >
                  {choice}
                </button>
              ),
            )}
          </div>
          {result && (
            <div className={s.feedback} role="status">
              <b>
                {result.correct}/{round.round} correct · {result.expected}
              </b>
              <p>
                You chose {answer}. {result.reason}
              </p>
              {result.following ? (
                <button
                  onClick={() => {
                    deal(result.following);
                    reveal(null);
                  }}
                >
                  Next round <ArrowRight />
                </button>
              ) : (
                <button onClick={start}>
                  <RotateCcw /> Play again
                </button>
              )}
            </div>
          )}
        </>
      )}
      <p className={s.caption}>
        First response only. Each round uses a synthetic provider replay. Your
        score stays separate from the human study and release queue.
      </p>
    </section>
  );
}
