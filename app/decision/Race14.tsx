import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Database,
  Eye,
  LockKeyhole,
  RotateCcw,
  ShieldAlert,
  Shuffle,
  Wallet,
  Globe,
} from "lucide-react";
import { usd } from "../incident/model";
import recordings from "../../evaluation/v14/race.json";
import {
  checked,
  predict,
  timings,
  other,
  type Plan,
  type Refund,
  type Receipt,
  type Sender,
  type Timing,
  type TransferReceipt,
} from "./race-plan";

async function readRace(plan: Plan, offline: boolean, signal: AbortSignal) {
  if (offline) {
    const matches = recordings.filter(
      (row) =>
        row.schedule === plan.schedule &&
        (plan.schedule === "deadlock" ||
          (row.first === plan.first && row.policy === plan.policy)),
    );
    if (matches.length !== 1) throw Error("incomplete");
    return checked(plan, matches[0]);
  }
  for (const delay of [0, 350, 900, 1500]) {
    if (delay) await new Promise<void>((done) => setTimeout(done, delay));
    signal.throwIfAborted();
    const response = await fetch("/api/field/race", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(plan),
      signal,
      cache: "no-store",
    });
    if (response.status === 429) continue;
    if (response.status === 401 || response.status === 403)
      throw Error("reviewer");
    if (!response.ok) throw Error("service");
    return checked(plan, await response.json());
  }
  throw Error("busy");
}

function TransferJournal({ receipt }: { receipt: TransferReceipt }) {
  const winner = other(receipt.victim);
  const { balances } = receipt.survivor;
  return (
    <>
      <p id="race14-observation">
        PostgreSQL aborted <b>{receipt.victim}</b> with SQLSTATE{" "}
        <code>{receipt.sqlstate}</code>. {winner} committed first. Before retry,
        Wallet held {usd(balances.Wallet)} and Portal held{" "}
        {usd(balances.Portal)}. Only {winner}’s two legs existed.
      </p>
      <table aria-label="Committed transfer journal">
        <thead>
          <tr>
            <th scope="col">Transfer</th>
            <th scope="col">Account</th>
            <th scope="col">Change</th>
          </tr>
        </thead>
        <tbody>
          {receipt.final.legs.map(([sender, account, attempt, delta]) => (
            <tr key={sender + account}>
              <th scope="row">
                {sender}
                {attempt === 2 ? " retry" : ""}
              </th>
              <td>{account}</td>
              <td>
                {delta > 0 ? "+" : ""}
                {usd(delta)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p>
        The retry repeated both legs of {receipt.retry}’s transfer once. Four
        entries net to $0.00. Both balances stay positive and still total
        $200.00.
      </p>
    </>
  );
}

function Comparison({
  expected,
  observed,
  offline,
}: {
  expected: Receipt;
  observed: Receipt | null;
  offline: boolean;
}) {
  const rows: [string, string, string][] = [];
  if (expected.schedule === "deadlock") {
    const actual = observed?.schedule === "deadlock" ? observed : null;
    rows.push(
      ["Wait cycle", "Two edges", actual ? actual.cycle.length + " edges" : ""],
      ["Victim", "Either writer", actual?.victim ?? ""],
      ["Retry", "Aborted transfer", actual?.retry ?? ""],
      [
        "Wallet balance",
        usd(expected.final.balances.Wallet),
        actual ? usd(actual.final.balances.Wallet) : "",
      ],
      [
        "Portal balance",
        usd(expected.final.balances.Portal),
        actual ? usd(actual.final.balances.Portal) : "",
      ],
    );
  } else {
    const actual = observed?.schedule !== "deadlock" ? observed : null;
    const credit = (r: typeof expected, name: Sender) => {
      const entry = r.final.journal.find((row) => row[1] === name);
      return entry ? (entry[4] ? usd(entry[4]) : "Declined") : "Rolled back";
    };
    rows.push(
      [
        "Second read",
        usd(expected.opening[1]),
        actual ? usd(actual.opening[1]) : "",
      ],
      [
        "Blocked by",
        expected.blockedBy ?? "No wait",
        actual ? (actual.blockedBy ?? "No wait") : "",
      ],
      [
        "After release",
        usd(expected.released.remaining),
        actual ? usd(actual.released.remaining) : "",
      ],
      ...([expected.first, other(expected.first)] as const).map(
        (name): [string, string, string] => [
          name + " credit",
          credit(expected, name),
          actual ? credit(actual, name) : "",
        ],
      ),
      [
        "Final balance",
        usd(expected.final.remaining),
        actual ? usd(actual.final.remaining) : "",
      ],
    );
  }
  const over =
    observed &&
    observed.schedule !== "deadlock" &&
    observed.final.remaining < 0;
  return (
    <div className="r14-comparison">
      <table aria-label="Predicted and observed schedule">
        <thead>
          <tr>
            <th scope="col">Checkpoint</th>
            <th scope="col">Predicted</th>
            <th scope="col">{offline ? "Recorded" : "Observed"}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, prediction, value]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{prediction}</td>
              <td>{value || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {observed && (
        <>
          <strong
            id="race14-outcome"
            className="r14-outcome"
            data-over={!!over}
          >
            {over ? <ShieldAlert aria-hidden /> : <CheckCircle2 aria-hidden />}{" "}
            {over
              ? "Prediction matched · $10.00 overpaid"
              : "Prediction matched · Balances verified"}
          </strong>
          {observed.schedule === "deadlock" ? (
            <TransferJournal receipt={observed} />
          ) : (
            <p id="race14-observation">
              The observer saw {usd(observed.during.remaining)} and no journal
              entries while {observed.first} held the row.{" "}
              {observed.schedule === "rollback"
                ? "Rolling back removed both the debit and the credit record."
                : over
                  ? "Checking the old $100 let both credits through."
                  : "The second request was recorded without posting another credit."}
            </p>
          )}
        </>
      )}
    </div>
  );
}

const choices = Object.keys(timings) as Timing[];
const start: Refund = {
  schedule: "wait",
  first: "Wallet",
  policy: "candidate",
};
const errorText: Record<string, string> = {
  reviewer: "Only a reviewer can start a live schedule.",
  busy: "Both replay slots are in use. Try again shortly.",
  incomplete:
    "The receipt does not match the selected schedule. Results withheld.",
};
export function Race14({
  offline = false,
  heading: Heading = "h2",
}: {
  offline?: boolean;
  heading?: "h1" | "h2";
}) {
  const [refund, setRefund] = useState(start);
  const [transfer, setTransfer] = useState(false);
  const [step, move] = useState(0);
  const [evidence, setEvidence] = useState<Receipt | null>(null);
  const [pending, wait] = useState(false);
  const [error, warn] = useState("");
  const controller = useRef<AbortController | null>(null);
  const result = useRef<HTMLDivElement>(null);
  const next = useRef<HTMLButtonElement>(null);
  useEffect(() => () => controller.current?.abort(), []);
  useLayoutEffect(() => {
    if (!error && !evidence) return;
    result.current?.focus({ preventScroll: true });
    result.current?.scrollIntoView({ block: "nearest" });
  }, [error, evidence]);
  const plan: Plan = transfer ? { schedule: "deadlock" } : refund;
  const { steps, receipt } = predict(plan);
  const frame = steps[step];
  const atEnd = step === steps.length - 1;
  const waiting = frame.blocked && frame.blocked !== "both" && !transfer;
  function select(change: Partial<Refund> | "deadlock", index = 0) {
    if (controller.current) return;
    setTransfer(change === "deadlock");
    if (change !== "deadlock") setRefund({ ...refund, ...change });
    move(index);
    warn("");
    setEvidence(null);
  }
  async function compare() {
    if (controller.current) return;
    const active = new AbortController();
    controller.current = active;
    const timeout = setTimeout(() => active.abort(), 15000);
    wait(true);
    setEvidence(null);
    warn("");
    try {
      const receipt = await readRace(plan, offline, active.signal);
      active.signal.throwIfAborted();
      setEvidence(receipt);
    } catch (e) {
      warn(
        errorText[e instanceof Error ? e.message : ""] ??
          "PostgreSQL could not verify the schedule. Check the local service and try again.",
      );
    } finally {
      clearTimeout(timeout);
      controller.current = null;
      wait(false);
    }
  }
  return (
    <section data-race14="" className="r14" aria-labelledby="race14-heading">
      <div className="r14-eyebrow">
        <Shuffle aria-hidden /> PostgreSQL ·{" "}
        {offline ? "Recorded locally" : "Live on request"}
      </div>
      <Heading id="race14-heading" tabIndex={-1}>
        Race the refunds
      </Heading>
      <p>
        {transfer
          ? "A separate transfer drill. Wallet and Portal each start with $100 and send money in opposite directions. Watch PostgreSQL break a circular wait."
          : "Two channels share one $100 payment. Step through the writes, then compare your schedule with " +
            (offline
              ? "a recorded PostgreSQL run."
              : "a fresh PostgreSQL run.")}
      </p>
      <div
        className="r14-choices"
        role="group"
        aria-label="Transaction schedule"
      >
        {choices.map((schedule) => (
          <button
            key={schedule}
            type="button"
            aria-pressed={schedule === plan.schedule}
            disabled={pending}
            onClick={() =>
              select(schedule === "deadlock" ? schedule : { schedule })
            }
          >
            {timings[schedule]}
          </button>
        ))}
      </div>
      {!transfer && (
        <div className="r14-selectors">
          <div role="group" aria-label="Who writes first?">
            <b>First to write</b>
            {(["Wallet", "Portal"] as const).map((name) => (
              <button
                key={name}
                type="button"
                aria-pressed={name === refund.first}
                disabled={pending}
                onClick={() => select({ first: name })}
              >
                {name} · {name === "Wallet" ? "$60" : "$50"}
              </button>
            ))}
          </div>
          <div role="group" aria-label="When to check the balance">
            <b>Check balance</b>
            {(["candidate", "guarded"] as const).map((policy) => (
              <button
                key={policy}
                type="button"
                aria-pressed={policy === refund.policy}
                disabled={pending}
                onClick={() => select({ policy })}
              >
                {policy === "candidate" ? "At read" : "At update"}
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="r14-layout">
        <div className="r14-walk">
          <div className="r14-gauge" aria-hidden>
            {steps.map((s, i) => (
              <i key={s.title} data-done={i <= step} />
            ))}
          </div>
          {/* The visual timeline updates several cells per step. Announce a
              single sentence so screen readers don't repeat the SQL and lanes. */}
          <span className="r14-announcement" role="status" aria-atomic="true">
            {`Step ${step + 1} of ${steps.length}. ${frame.title}. ${frame.detail}`}
          </span>
          <div>
            <div className="r14-eyebrow">
              Prediction · Step {step + 1} of {steps.length}
            </div>
            <h3>{frame.title}</h3>
            <p>{frame.detail}</p>
            <div className="r14-lanes">
              {(
                [
                  ["Wallet", Wallet, frame.wallet],
                  ["Portal", Globe, frame.portal],
                  ["Public", Eye, frame.visible],
                ] as const
              ).map(([label, Icon, status]) => (
                <div
                  key={label}
                  data-blocked={
                    label !== "Public" &&
                    (frame.blocked === "both" || frame.blocked === label)
                  }
                >
                  <span>
                    <Icon aria-hidden />
                    {label}
                  </span>{" "}
                  <b>
                    {frame.blocked &&
                      (frame.blocked === label ||
                        (frame.blocked === "both" && label !== "Public")) && (
                        <LockKeyhole aria-hidden />
                      )}
                    {status}
                  </b>
                </div>
              ))}
            </div>
            <code>{frame.action}</code>
          </div>
          <div className="r14-controls">
            <button
              type="button"
              aria-label="Previous step"
              disabled={!step || pending}
              onClick={() => {
                if (step === 1) next.current?.focus();
                move(step - 1);
              }}
            >
              <ArrowLeft aria-hidden />
            </button>
            <button
              type="button"
              ref={next}
              disabled={pending}
              onClick={() => move(atEnd ? 0 : step + 1)}
            >
              {atEnd ? (
                <>
                  <RotateCcw aria-hidden />
                  Restart steps
                </>
              ) : (
                <>
                  Next step
                  <ArrowRight aria-hidden />
                </>
              )}
            </button>
            {waiting && (
              <button
                type="button"
                disabled={pending}
                onClick={() => {
                  next.current?.focus();
                  select(
                    {
                      schedule:
                        refund.schedule === "wait" ? "rollback" : "wait",
                    },
                    step + 1,
                  );
                }}
              >
                {refund.schedule === "wait"
                  ? "Roll back instead"
                  : "Commit instead"}
              </button>
            )}
          </div>
        </div>
        <div className="r14-results">
          <h3>What reaches the ledger?</h3>
          <p>
            {offline
              ? "Check a saved local observation. No database runs in this tour."
              : "A new run uses two writers and a read-only observer. No transaction stays open between clicks."}
          </p>
          <button
            type="button"
            disabled={pending}
            className="r14-launch"
            onClick={() => void compare()}
          >
            <Database aria-hidden />
            {pending
              ? "Checking…"
              : offline
                ? "Compare recording"
                : "Run in PostgreSQL"}
          </button>
          <div
            ref={result}
            tabIndex={-1}
            role="region"
            aria-label="Schedule comparison"
            aria-describedby={
              evidence ? "race14-outcome race14-observation" : undefined
            }
          >
            {error && <p role="alert">{error}</p>}
            <Comparison
              expected={receipt}
              observed={evidence}
              offline={offline}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
