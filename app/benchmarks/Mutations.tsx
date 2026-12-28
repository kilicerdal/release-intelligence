import { useState } from "react";
import {
  ArrowRight,
  Check,
  ChevronRight,
  ShieldCheck,
  ShieldAlert,
  Plus,
  CircleMinus,
} from "lucide-react";
import data from "../../evaluation/benchmarks/report.json";

const { probes, mutants } = data.python;
const labels = {
  statuses: "HTTP sequence",
  balance: "Final balance",
  debits: "Ledger entries",
  state: "Payment state",
  identity: "Same transfer",
};
type Field = keyof typeof labels;
type Actual = (typeof probes)[number]["expected"];
function format(key: Field, values: Actual) {
  if (key === "balance") return dollars(values.balance);
  if (key === "statuses") return values.statuses.join(" → ");
  if (key === "identity") return values.identity ? "Yes" : "No";
  return values[key];
}
const dollars = (cents: number) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(
    cents / 100,
  );
const all = probes.map((_, i) => i);
const base = [0, 1];

export function Mutations() {
  const [chosen, pick] = useState(base);
  const [focus, inspect] = useState(3);
  const [probe, examine] = useState(4);
  const [onlyMisses, filter] = useState(false);
  const active = mutants[focus];
  const witness = probes[probe];
  const cell = active.results[probe];
  const lost = witness.lost.filter(Boolean).length;
  const killed = mutants.map((m) =>
    chosen.some((i) => m.results[i].failed.length),
  );
  const count = killed.filter(Boolean).length;
  const misses = killed.length - count;
  const chosenSet = new Set(chosen);
  function toggle(i: number) {
    if (chosenSet.has(i)) {
      if (chosen.length === 1) return;
      pick(chosen.filter((n) => n !== i));
    } else pick([...chosen, i]);
  }
  function select(i: number) {
    inspect(i);
    examine(mutants[i].results.findIndex((c) => c.failed.length > 0));
  }
  function preset(indices: number[]) {
    pick(indices);
    filter(false);
  }
  const trigger = active.results.findIndex((c) => c.failed.length > 0);
  return (
    <div className="bm-mutations">
      <div className="bm-intro">
        <div>
          <small>Python · Settlement providers</small>
          <h2>Which faults slip through?</h2>
          <p>
            A mutation changes one behavior. A test kills it when the changed
            code fails and the healthy provider passes. Build a suite from the
            recorded checks.
          </p>
        </div>
        <div className="bm-ledger" role="status" aria-atomic="true">
          <div className="bm-count">
            <span>
              {count}
              <em> / {mutants.length}</em>
            </span>
            <b>{misses} survived</b>
          </div>
          <div className="bm-slices" aria-hidden>
            {killed.map((hit, i) => (
              <i key={i} data-hit={hit} />
            ))}
          </div>
          <span>
            {count} killed across {chosen.length}{" "}
            {chosen.length === 1 ? "probe" : "probes"}
          </span>
        </div>
      </div>
      <section className="bm-suite" aria-label="Probe selection">
        <div className="bm-row">
          <h3>Choose your probes</h3>
          <div className="bm-toggles" role="group" aria-label="Suite presets">
            <button
              aria-pressed={
                chosen.length === 2 && base.every((i) => chosenSet.has(i))
              }
              onClick={() => preset(base)}
            >
              Baseline
            </button>
            <button
              aria-pressed={chosen.length === all.length}
              onClick={() => preset(all)}
            >
              All seven
            </button>
          </div>
        </div>
        <div className="bm-options">
          {probes.map((p, i) => (
            <button
              key={p.name}
              onClick={() => toggle(i)}
              disabled={chosen.length === 1 && chosenSet.has(i)}
              aria-pressed={chosenSet.has(i)}
            >
              {chosenSet.has(i) ? <Check aria-hidden /> : <Plus aria-hidden />}
              <span>{p.name}</span>
            </button>
          ))}
        </div>
        <p>
          Each probe checks status, balance, debit count, settlement state and
          transfer identity. Select at least one.
        </p>
      </section>
      <div className="bm-panel">
        <section aria-label="Payment mutations">
          <div className="bm-row bm-heading">
            <h3>Mutations</h3>
            <button
              className="bm-filter"
              aria-pressed={onlyMisses}
              onClick={() => filter(!onlyMisses)}
            >
              {onlyMisses ? <Check aria-hidden /> : <CircleMinus aria-hidden />}{" "}
              Survivors only
            </button>
          </div>
          <div className="bm-nav-list">
            {mutants.map((m, i) => {
              if (onlyMisses && killed[i]) return null;
              return (
                <button
                  key={m.name}
                  aria-pressed={focus === i}
                  onClick={() => select(i)}
                >
                  <span>{m.name}</span>
                  <span className={killed[i] ? "bm-success" : "bm-warning"}>
                    {killed[i] ? (
                      <ShieldCheck aria-hidden />
                    ) : (
                      <ShieldAlert aria-hidden />
                    )}
                    {killed[i] ? "Killed" : "Survived"}
                  </span>
                  <ChevronRight aria-hidden />
                </button>
              );
            })}
          </div>
          {onlyMisses && !misses && (
            <div className="bm-empty">
              <h3>No survivors</h3>
              <p>All six faults were exposed by your probes.</p>
              <button onClick={() => filter(false)}>Show every mutation</button>
            </div>
          )}
          <p className="bm-footnote">
            The baseline uses a $25 payment and one retry. This fixed exercise
            is separate from the full property-based mutation gate.
          </p>
        </section>
        <section className="bm-proof" aria-label="Selected mutation">
          <div className="bm-row">
            <small>
              Selected mutation · {String(focus + 1).padStart(2, "0")}
            </small>
            <b className={killed[focus] ? "bm-success" : "bm-warning"}>
              {killed[focus] ? "Killed" : "Survived"}
            </b>
          </div>
          <h3>{active.name}</h3>
          <p>{active.effect}</p>
          <div className="bm-witness">
            <label>
              Inspect a recorded probe
              <select
                value={probe}
                onChange={(e) => examine(Number(e.target.value))}
              >
                {probes.map((p, i) => (
                  <option key={p.name} value={i}>
                    {p.name} · {dollars(p.amount)}
                  </option>
                ))}
              </select>
            </label>
            <span>
              {chosenSet.has(probe) ? "In your suite" : "Outside your suite"} ·{" "}
              {lost} lost {lost === 1 ? "response" : "responses"}
            </span>
          </div>
          <div role="status" aria-live="polite" className="bm-outcome">
            <strong>
              {cell.failed.length
                ? "This probe exposes the mutation."
                : "This probe misses the mutation."}
            </strong>
            <table>
              <thead>
                <tr>
                  <th scope="col">Check</th>
                  <th scope="col">Healthy</th>
                  <th scope="col">Mutant</th>
                </tr>
              </thead>
              <tbody>
                {(Object.keys(labels) as Field[]).map((key) => (
                  <tr key={key} data-failed={cell.failed.includes(key)}>
                    <th scope="row">{labels[key]}</th>
                    <td>{format(key, witness.expected)}</td>
                    <td>
                      {format(key, cell.actual)}
                      {cell.failed.includes(key) && <b>Mismatch</b>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="bm-row bm-action">
            <code>{active.source}</code>
            {cell.failed.length && !chosenSet.has(probe) ? (
              <button className="bm-primary" onClick={() => toggle(probe)}>
                Add this probe <Plus aria-hidden />
              </button>
            ) : !cell.failed.length ? (
              <button onClick={() => examine(trigger)}>
                Show a failing probe <ArrowRight aria-hidden />
              </button>
            ) : (
              <span className="bm-success">
                <Check aria-hidden />
                Covered by this probe
              </span>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

export function Java() {
  const [idx, select] = useState(0);
  const row = data.java[idx];
  return (
    <div className="bm-java">
      <div className="bm-intro">
        <div>
          <small>Java · PIT mutation testing</small>
          <h2>Which test caught the change?</h2>
          <p>
            Inspect mutations of the legacy receipt validator. PIT recorded the
            JUnit method that killed each change. The bytecode index separates
            changes on the same line.
          </p>
        </div>
        <div className="bm-ledger">
          <div className="bm-count">
            <span>
              {data.java.length}
              <em> / {data.java.length}</em>
            </span>
            <b>0 survived</b>
          </div>
          <div className="bm-slices" aria-hidden>
            {data.java.map((r, i) => (
              <i key={i} data-hit={r.status === "KILLED"} />
            ))}
          </div>
          <span>Archived PIT results · v4</span>
        </div>
      </div>
      <div className="bm-panel">
        <section aria-label="Java mutations">
          <div className="bm-row bm-heading">
            <h3>LegacyReceipt.accepts</h3>
          </div>
          <div className="bm-nav-list">
            {data.java.map((r, i) => (
              <button
                aria-pressed={idx === i}
                key={i}
                onClick={() => select(i)}
              >
                <span>
                  Line {r.line} · Index {r.index}
                </span>
                <span>
                  {r.operator.startsWith("Negate")
                    ? "Negate"
                    : r.operator.startsWith("BooleanTrue")
                      ? "Return true"
                      : "Return false"}
                </span>
                <ChevronRight aria-hidden />
              </button>
            ))}
          </div>
        </section>
        <section className="bm-proof" aria-label="Java result" role="status">
          <div className="bm-row">
            <small>Bytecode index {row.index}</small>
            <b className="bm-success">
              <ShieldCheck aria-hidden />
              Killed
            </b>
          </div>
          <h3>LegacyReceipt.java · Line {row.line}</h3>
          <pre>{row.code}</pre>
          <small>Mutation operator</small>
          <p>{row.operator}</p>
          <p>{row.change}</p>
          <small>Killing test</small>
          <code>LegacyReceiptTest.{row.test}()</code>
          <p>
            {row.test === "verifiesMoneyAndState"
              ? "Checks amount, currency unit, payment state and response status on a $25 receipt."
              : "Requires HTTP 409 and the documented insufficient-funds code for a decline."}
          </p>
          <small>Source report</small>
          <code>evaluation/v4/pit.xml</code>
          <p>
            The archive identifies a test method. It does not isolate a
            particular assertion within that method.
          </p>
        </section>
      </div>
    </div>
  );
}
