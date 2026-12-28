import { useEffect, useState } from "react";
import { Check, Circle, Download, Minus } from "lucide-react";
import report from "../../evaluation/research/report.json";
import {
  active,
  dateAt,
  detected,
  download,
  faults,
  loadEntries,
  optimize,
  storageKey,
  tests,
  valid,
  type Probe,
  type Quarantine,
  type Scenario,
} from "./model";
import s from "./research.module.css";

const list = (values: string[]) => values.join(", ") || "None";
const format = (value: unknown) =>
  Array.isArray(value) ? "[" + value.join(", ") + "]" : String(value);
const faultName = (id: string) => faults.find((f) => f.id === id)?.title;

function Matrix({
  test,
  choose,
  strengthened,
  scenario,
}: {
  test: Probe;
  choose: (id: string) => void;
  strengthened: boolean;
  scenario: Scenario;
}) {
  return (
    <section className={s.card} aria-label="Fault matrix">
      <h2>Fault matrix</h2>
      <p>
        Choose a test to inspect its assertions. Each column represents a
        different fault.
      </p>
      <div className={s.legend}>
        <span>
          <Check aria-hidden /> Caught
        </span>
        <span>
          <Circle aria-hidden /> Unchecked difference
        </span>
        <span>
          <Minus aria-hidden /> Same result
        </span>
      </div>
      <div className={s.matrix}>
        <div className={s.head} aria-hidden="true">
          <b>Test</b>
          {faults.map((f) => (
            <span key={f.id} title={f.title}>
              {f.id}
            </span>
          ))}
        </div>
        {tests.map((row) => {
          const found = detected(row, strengthened);
          const missed = Object.keys(row.mismatches).filter(
            (id) => !found.includes(id),
          );
          const state = scenario.excluded.includes(row.id)
            ? "Quarantined"
            : scenario.plan.selected.includes(row.id)
              ? "Selected"
              : "Reserve";
          return (
            <button
              key={row.id}
              data-state={state}
              aria-pressed={test.id === row.id}
              aria-label={
                row.id +
                " · " +
                row.title +
                " · " +
                state +
                " · Caught " +
                list(found) +
                " · Unchecked " +
                list(missed)
              }
              onClick={() => choose(row.id)}
            >
              <span>{row.id}</span>
              {faults.map((f) => {
                const caught = found.includes(f.id);
                const Icon = caught
                  ? Check
                  : missed.includes(f.id)
                    ? Circle
                    : Minus;
                return (
                  <span
                    key={f.id}
                    title={f.title}
                    data-cell={
                      caught ? "hit" : missed.includes(f.id) ? "miss" : "same"
                    }
                  >
                    <Icon aria-hidden />
                  </span>
                );
              })}
            </button>
          );
        })}
      </div>
      <details className={s.insight}>
        <summary>Fault descriptions</summary>
        {faults.map((f) => (
          <p key={f.id}>
            <b>{f.id}</b> · {f.title}
          </p>
        ))}
      </details>
    </section>
  );
}

function Inspect({
  test,
  strengthened,
  scenario,
}: {
  test: Probe;
  strengthened: boolean;
  scenario: Scenario;
}) {
  const [focus, set] = useState("F1");
  const observed = Object.keys(test.mismatches);
  const found = detected(test, strengthened);
  const fault = observed.includes(focus) ? focus : observed[0];
  const fields = test.mismatches[fault] ?? [];
  const actual = test.observed[fault]!;
  const checks = strengthened ? [...test.asserts, "ids"] : test.asserts;
  const comparable = tests.filter((t) => t.id !== test.id);
  const same = comparable
    .filter(
      (t) =>
        [...detected(t, strengthened)].sort().join() ===
        [...found].sort().join(),
    )
    .map((t) => t.id);
  const unique = found.filter(
    (id) => !comparable.some((t) => detected(t, strengthened).includes(id)),
  );
  return (
    <section className={s.card} aria-label="Assertion inspector">
      <small>
        {scenario.excluded.includes(test.id)
          ? "Quarantined"
          : scenario.plan.selected.includes(test.id)
            ? "In the minimum"
            : "Outside the minimum"}
      </small>
      <h2>
        {test.id} · {test.title}
      </h2>
      <p>
        Opening 100¢ ·{" "}
        {test.steps
          .map(
            (step) =>
              step.id +
              " " +
              step.amount +
              "¢" +
              (step.timeout ? " timeout" : ""),
          )
          .join(" → ")}
      </p>
      <div className={s.chips} role="group" aria-label="Differing fault">
        {observed.map((id) => (
          <button key={id} aria-pressed={id === fault} onClick={() => set(id)}>
            {id}
          </button>
        ))}
      </div>
      <div className={s.line}>
        <h3>{faultName(fault)}</h3>
        <span className={s.flag} data-pass={found.includes(fault)}>
          {found.includes(fault) ? "Caught" : "Missed"}
        </span>
      </div>
      <dl className={s.diff}>
        {fields.map((field) => (
          <div key={field}>
            <dt>
              {field} · {checks.includes(field) ? "checked" : "unchecked"}
            </dt>
            <dd>
              {format(test.expected[field])} → {format(actual[field])}
            </dd>
          </div>
        ))}
      </dl>
      <p>Checks · {checks.join(", ")}</p>
      <div className={s.note}>
        <b>
          {found.length} caught across {observed.length} changed outcomes
        </b>
        <p>Same detection set · {list(same)}</p>
        <p>Only this probe catches · {list(unique)}</p>
      </div>
      <details className={s.insight}>
        <summary>What does each assertion contribute?</summary>
        <p>
          Faults lost if one check is removed from this test, with the others
          unchanged.
        </p>
        {checks.map((key) => (
          <p key={key}>
            <b>{key}</b> ·{" "}
            {list(
              found.filter(
                (f) =>
                  test.mismatches[f]
                    ?.filter((k) => checks.includes(k))
                    .join() === key,
              ),
            )}
          </p>
        ))}
        <p>Additional detections from each unchecked field alone.</p>
        {Object.keys(test.expected)
          .filter((k) => !checks.includes(k))
          .map((k) => (
            <p key={k}>
              <b>{k}</b> ·{" "}
              {list(
                (test.additional[k] ?? []).filter((f) => !found.includes(f)),
              )}
            </p>
          ))}
      </details>
    </section>
  );
}

function Register({
  entries,
  save,
  today,
  asOf,
  review,
  strengthened,
}: {
  entries: Quarantine[];
  save: (next: Quarantine[]) => void;
  today: string;
  asOf: string;
  review: (day: string) => void;
  strengthened: boolean;
}) {
  const [id, select] = useState("T07");
  const existing = entries.find((row) => row.id === id);
  const initialExpiry = (record?: Quarantine) =>
    record && record.expires > today
      ? record.expires
      : today
        ? dateAt(today, 7)
        : "";
  const [owner, assign] = useState(existing?.owner ?? "");
  const [reason, explain] = useState(existing?.reason ?? "");
  const [expires, setDate] = useState(initialExpiry(existing));
  const [error, warn] = useState("");
  const entry = {
    id,
    owner: owner.trim(),
    reason: reason.trim(),
    created: today,
    expires,
  };
  const others = entries.filter((r) => r.id !== id);
  const before = optimize(others, today, strengthened);
  const after = optimize([...others, entry], today, strengthened);
  const lost = after.lost.filter((f) => !before.lost.includes(f));
  const load = (value: string) => {
    const prior = entries.find((r) => r.id === value);
    select(value);
    assign(prior?.owner ?? "");
    explain(prior?.reason ?? "");
    setDate(initialExpiry(prior));
    warn("");
  };
  return (
    <div className={s.pair}>
      <section className={s.card} aria-label="Quarantine editor">
        <h2>Temporary exception</h2>
        <p>
          These scenarios stay in this browser. Use a team alias and a synthetic
          reason.
        </p>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (!valid(entry)) {
              warn(
                "Supply an owner, reason and an expiry within the next 30 days.",
              );
              return;
            }
            save([...others, entry]);
            review("");
            warn("");
          }}
        >
          <label>
            Test to quarantine
            <select value={id} onChange={(e) => load(e.target.value)}>
              {tests.map((test) => (
                <option key={test.id} value={test.id}>
                  {test.id} · {test.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            Owner
            <input
              value={owner}
              onChange={(e) => assign(e.target.value)}
              autoComplete="off"
              required
              maxLength={64}
              placeholder="Payments QA"
            />
          </label>
          <label>
            Reason
            <input
              value={reason}
              onChange={(e) => explain(e.target.value)}
              autoComplete="off"
              required
              maxLength={240}
              placeholder="Investigating an intermittent fixture failure"
            />
          </label>
          <label>
            Expires on (UTC)
            <input
              type="date"
              required
              value={expires}
              min={today ? dateAt(today, 1) : ""}
              max={today ? dateAt(today, 30) : ""}
              onChange={(e) => setDate(e.target.value)}
            />
          </label>
          <div className={s.note} data-risk={!!lost.length} role="status">
            <b>{id} · Exposure today</b>
            <p>
              {lost.length
                ? lost.map((f) => f + " · " + faultName(f)).join(", ")
                : "No additional loss on this fault set."}
            </p>
          </div>
          {error && <p role="alert">{error}</p>}
          <button type="submit" disabled={!today}>
            {existing ? "Update quarantine" : "Quarantine test"}
          </button>
        </form>
      </section>
      <section className={s.card} aria-label="Quarantine register">
        <h2>Exception register</h2>
        <p>
          Move the review date forward to see the effect of expiry. Editing an
          exception always starts today.
        </p>
        <label>
          Review date (UTC)
          <input
            type="date"
            value={asOf}
            min={today}
            max={today ? dateAt(today, 30) : ""}
            onChange={(e) => {
              const value = e.target.value;
              review(value >= today && value <= dateAt(today, 30) ? value : "");
            }}
          />
        </label>
        {!entries.length && (
          <div className={s.note}>
            <b>No exceptions recorded</b>
            <p>
              Try T07 to see how a missing overdraft check affects the plan.
            </p>
          </div>
        )}
        {entries.map((row) => (
          <div key={row.id} className={s.entry}>
            <div className={s.line}>
              <h3>
                {row.id} · {row.owner}
              </h3>
              <span className={s.flag} data-pass={!active(row, asOf)}>
                {active(row, asOf)
                  ? "Active"
                  : row.created > asOf
                    ? "Pending"
                    : "Expired"}
              </span>
            </div>
            <p>{row.reason}</p>
            <p>
              {row.created} → {row.expires} UTC
            </p>
            <div className={s.chips}>
              <button
                type="button"
                aria-label={"Edit " + row.id}
                onClick={() => load(row.id)}
              >
                Edit
              </button>
              <button
                type="button"
                aria-label={"Restore " + row.id}
                onClick={() => {
                  save(entries.filter((entry) => entry.id !== row.id));
                  if (row.id === id) {
                    assign("");
                    explain("");
                    setDate(initialExpiry());
                    warn("");
                  }
                }}
              >
                Restore test
              </button>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
}

export function Suite({ quarantine }: { quarantine: boolean }) {
  const [entries, store] = useState<Quarantine[]>([]);
  const [today, now] = useState("");
  const [preview, review] = useState("");
  const [warning, setWarning] = useState("");
  const [strengthened, strengthen] = useState(false);
  const [testId, choose] = useState("T01");
  useEffect(() => {
    const refresh = () => now(new Date().toISOString().slice(0, 10));
    const read = () => {
      try {
        store(loadEntries(localStorage.getItem(storageKey)));
        setWarning("");
      } catch {
        store([]);
        setWarning(
          "Could not read the saved exceptions. The plan currently includes all tests. Saving will replace any unreadable exceptions.",
        );
      }
    };
    const sync = (event: StorageEvent) => {
      if (event.key === storageKey || event.key === null) read();
    };
    refresh();
    read();
    const timer = setInterval(refresh, 60000);
    window.addEventListener("storage", sync);
    return () => {
      clearInterval(timer);
      window.removeEventListener("storage", sync);
    };
  }, []);
  const save = (next: Quarantine[]) => {
    store(next);
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
      setWarning("");
    } catch {
      setWarning(
        "Changes are temporary because local storage is unavailable. Export the plan before leaving.",
      );
    }
  };
  const asOf = preview > today ? preview : today;
  const scenario = optimize(entries, asOf, strengthened);
  const { plan, lost, excluded } = scenario;
  const test = tests.find((row) => row.id === testId)!;
  const activeTests = tests.filter((t) => !excluded.includes(t.id));
  return (
    <>
      <section className={s.card} aria-label="Minimum regression plan">
        <div className={s.line}>
          <h2>Minimum regression plan</h2>
          <label className={s.toggle}>
            <input
              type="checkbox"
              checked={strengthened}
              onChange={(e) => strengthen(e.target.checked)}
            />
            Assert debit IDs
          </label>
        </div>
        <dl className={s.stats} aria-live="polite">
          <div>
            <dt>Tests selected</dt>
            <dd>
              {plan.selected.length} / {activeTests.length}
            </dd>
          </div>
          <div>
            <dt>Settlement calls</dt>
            <dd>
              {plan.calls} / {activeTests.reduce((n, t) => n + t.calls, 0)}
            </dd>
          </div>
          <div>
            <dt>Faults caught</dt>
            <dd>
              {plan.detected.length} / {faults.length}
            </dd>
          </div>
          <div>
            <dt>Quarantined</dt>
            <dd>{excluded.length}</dd>
          </div>
        </dl>
        <p data-plan={plan.selected.join(",")}>
          <b>Run · {list(plan.selected)}</b>
        </p>
        <p>Surviving faults · {list(plan.survivors)}</p>
        {excluded.length > 0 && (
          <div className={s.note} data-risk={!!lost.length} role="status">
            <b>
              Excluded on {asOf} · {list(excluded)}
            </b>
            <p>Detection lost to quarantine · {list(lost)}</p>
          </div>
        )}
        {warning && <p role="alert">{warning}</p>}
        <div className={s.line}>
          <a href={quarantine ? "#suite" : "#quarantine"}>
            {quarantine ? "Inspect fault matrix" : "Manage quarantine"}
          </a>
          <button
            type="button"
            className={s.secondary}
            disabled={!today}
            onClick={() =>
              download("regression-plan", {
                suite: report.suiteHash,
                asOf,
                strengthened,
                quarantines: entries,
                plan,
              })
            }
          >
            <Download aria-hidden /> Export plan
          </button>
        </div>
        <details className={s.insight}>
          <summary>Why this subset?</summary>
          <p>
            The shortest subset must preserve every fault caught by the active
            tests. Fewer settlement calls break ties, followed by test ID. Both
            default plans were rerun against all ten faults. A quarantine change
            recomputes the subset in your browser.
          </p>
          <p>
            To execute an exported plan, use{" "}
            <code>
              .venv/bin/python -m assurance.research plan regression-plan.json
            </code>
            . The export includes the local owner and reason.
          </p>
        </details>
      </section>
      {quarantine ? (
        <Register
          key={today ? "ready" : "preparing"}
          entries={entries}
          save={save}
          today={today}
          asOf={asOf}
          review={review}
          strengthened={strengthened}
        />
      ) : (
        <div className={s.pair}>
          <Matrix
            test={test}
            choose={choose}
            scenario={scenario}
            strengthened={strengthened}
          />
          <Inspect
            test={test}
            scenario={scenario}
            strengthened={strengthened}
          />
        </div>
      )}
    </>
  );
}
