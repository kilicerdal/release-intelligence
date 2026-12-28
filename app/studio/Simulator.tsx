import { useEffect, useState } from "react";
import {
  Play,
  Pause,
  RotateCcw,
  SkipForward,
  SkipBack,
  WalletCards,
  Landmark,
  ArrowRight,
  ReceiptText,
} from "lucide-react";
import {
  compare,
  finding,
  money,
  names,
  opening,
  parseCents,
  variants,
  type Scenario,
  type EventState,
} from "./model";

function signal(e: EventState) {
  return !e.status
    ? "Waiting"
    : e.status === 409
      ? "Rejected"
      : e.status === 504
        ? "Timed out"
        : "Settled";
}
function transfer(e: EventState, i: number) {
  if (!e.status) return "Opening balance";
  if (e.status === 409) return "Funds check stopped request";
  if (!e.posted)
    return e.status === 200
      ? "Existing debit confirmed"
      : "Existing debit retained";
  return (
    "Posted debit " + e.debits + (i === 0 && e.debits > 1 ? " · duplicate" : "")
  );
}
export function Simulator({
  scenario,
  onChange,
  report,
}: {
  scenario: Scenario;
  onChange: (s: Scenario) => void;
  report: () => void;
}) {
  const [input, setInput] = useState((scenario.amount / 100).toFixed(2));
  const [index, at] = useState(0);
  const [playing, play] = useState(false);
  const [reduced, reduce] = useState(false);
  const cents = parseCents(input);
  const states = compare(scenario);
  const last = states.length - 1;
  const n = Math.min(index, last);
  const current = states[n],
    result = finding(current);
  useEffect(() => {
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const set = () => reduce(motion.matches);
    set();
    motion.addEventListener("change", set);
    return () => motion.removeEventListener("change", set);
  }, []);
  useEffect(() => {
    if (!playing) return;
    if (index >= last) {
      play(false);
      return;
    }
    const timer = window.setTimeout(() => at((v) => v + 1), 1700);
    return () => window.clearTimeout(timer);
  }, [index, last, playing]);
  function seek(v: number) {
    play(false);
    at(v);
  }
  function update(values: Partial<Scenario>) {
    seek(0);
    onChange({ ...scenario, ...values });
  }
  function start() {
    if (playing) {
      play(false);
      return;
    }
    if (n === last) at(0);
    else if (n === 0) at(1);
    play(true);
  }
  const node = current[0];
  return (
    <>
      <div className="st-headline">
        <div>
          <div className="st-eyebrow">
            Transaction replay · Simulated PR #184
          </div>
          <h2>Follow the money.</h2>
        </div>
        <p>
          One payment ID, three builds. Each starts with <b>$1,000</b>. Compare
          the same requests side by side.
        </p>
      </div>
      <div className="st-panel st-inputs">
        <label>
          Payment in USD
          <input
            inputMode="decimal"
            autoComplete="off"
            value={input}
            aria-invalid={cents === null}
            aria-describedby={cents === null ? "amount-error" : undefined}
            onChange={(e) => {
              const value = e.target.value;
              setInput(value);
              const v = parseCents(value);
              if (v !== null) update({ amount: v });
              else seek(0);
            }}
          />
        </label>
        <label>
          Lost confirmations
          <select
            value={scenario.lost}
            onChange={(e) => update({ lost: Number(e.target.value) })}
          >
            {[0, 1, 2, 3].map((l) => (
              <option value={l} key={l}>
                {l === 0
                  ? "None"
                  : l === 1
                    ? "First response"
                    : "First " + l + " responses"}
              </option>
            ))}
          </select>
        </label>
        <label>
          After timeout
          <select
            disabled={!scenario.lost}
            value={scenario.retry ? "retry" : "stop"}
            onChange={(e) => update({ retry: e.target.value === "retry" })}
          >
            <option value="retry">Retry until confirmed</option>
            <option value="stop">Stop after one attempt</option>
          </select>
        </label>
        <div className="st-presets">
          <b>Try an amount</b>
          <div>
            {[2500, 50001, 100001].map((value) => (
              <button
                key={value}
                aria-pressed={value === cents}
                onClick={() => {
                  setInput((value / 100).toFixed(2));
                  update({ amount: value });
                }}
              >
                {money(value)}
              </button>
            ))}
          </div>
        </div>
      </div>
      {cents === null ? (
        <p id="amount-error" role="alert" className="st-error">
          Enter $0.01 to $10,000.00 with up to two decimal places. The last
          valid scenario is unchanged.
        </p>
      ) : (
        <>
          <div className="st-panel st-playback">
            <div className="st-transport">
              <button className="st-primary" onClick={start}>
                {playing ? <Pause /> : <Play />}
                {playing ? "Pause" : n === last ? "Replay" : "Play requests"}
              </button>
              <button
                aria-label="Previous request"
                disabled={n === 0}
                onClick={() => seek(n - 1)}
              >
                <SkipBack />
              </button>
              <button
                aria-label="Next request"
                disabled={n === last}
                onClick={() => seek(n + 1)}
              >
                <SkipForward />
              </button>
              <button aria-label="Reset timeline" onClick={() => seek(0)}>
                <RotateCcw />
              </button>
              <div
                className="st-track"
                role="group"
                aria-label="Replay timeline"
              >
                {states.map((_, i) => (
                  <button
                    key={i}
                    aria-current={i === n ? "step" : undefined}
                    onClick={() => seek(i)}
                  >
                    {i === 0 ? "Start" : "Request " + i}
                  </button>
                ))}
              </div>
            </div>
            <div
              key={n}
              className={
                "st-animation " +
                (!reduced && n > 0 && node !== states[n - 1][0]
                  ? "st-moving"
                  : "")
              }
            >
              <div>
                <WalletCards />
                <b>Opening</b>
                <span>{money(opening)}</span>
              </div>
              <div className="st-route">
                <span>{n ? money(scenario.amount) : "Not sent"}</span>
                <i />
              </div>
              <div>
                <Landmark />
                <b>Candidate</b>
                <span>
                  {node.debits} {node.debits === 1 ? "debit" : "debits"}
                </span>
              </div>
              <div
                className={"st-route " + (node.status !== 200 ? "st-lost" : "")}
              >
                <span>
                  {n > 0 && node === states[n - 1][0]
                    ? "Stopped"
                    : node.status
                      ? "HTTP " + node.status
                      : "Pending"}
                </span>
                <i />
              </div>
              <div>
                <ReceiptText />
                <b>Receipt</b>
                <span>{signal(node)}</span>
              </div>
            </div>
            <div className="st-live" aria-live="polite" aria-atomic="true">
              <div className="st-comparison">
                {current.map((item, i) => {
                  const stopped = n > 0 && current[i] === states[n - 1][i];
                  const error =
                    item.balance !== current[2].balance ||
                    item.status !== current[2].status;
                  return (
                    <div
                      key={variants[i]}
                      className={error ? "st-difference" : ""}
                    >
                      <div className="st-row">
                        <h3>{names[variants[i]]}</h3>
                        <span>
                          {item.status || "Start"} · {signal(item)}
                        </span>
                      </div>
                      <div className="st-amount">{money(item.balance)}</div>
                      <div className="st-bar">
                        <i
                          style={{
                            width: (100 * item.balance) / opening + "%",
                          }}
                        />
                      </div>
                      <b>
                        {item.debits} {item.debits === 1 ? "debit" : "debits"} ·{" "}
                        {item.state}
                      </b>
                      <small>
                        {stopped
                          ? "Already stopped · no new request"
                          : transfer(item, i)}
                      </small>
                    </div>
                  );
                })}
              </div>
              <div className={"st-result " + result.severity}>
                <strong>{result.title}</strong>
                <p>{result.text}</p>
              </div>
            </div>
          </div>
          <div className="st-end">
            <p>
              The downloadable brief uses the final step, even if paused. No
              bank requests leave this browser.
            </p>
            <button
              onClick={() => {
                seek(last);
                report();
              }}
            >
              View report <ArrowRight />
            </button>
          </div>
        </>
      )}
    </>
  );
}
