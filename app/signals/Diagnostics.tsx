import { useState } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { cost, url, history, type Pair, type Case } from "./data";

export function Badge({ label }: { label: string }) {
  const level = ["Breaking", "Failed"].includes(label)
    ? "bad"
    : ["Review", "Intermittent", "Insufficient"].includes(label)
      ? "warning"
      : "ok";
  return <strong className={"sig-badge sig-" + level}>{label}</strong>;
}
function format(key: string, value: unknown) {
  if (key === "balance" && typeof value === "number") return cost(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return Array.isArray(value) ? value.join(" → ") : String(value);
}

export function Evidence({
  row,
  before,
  focus,
}: {
  row: Case;
  before?: Case;
  focus?: number;
}) {
  const initial = focus ?? row.outcomes.findIndex((v) => v === "fail");
  const [index, setIndex] = useState(Math.max(0, initial));
  const run = row.runs[index];
  const prior = before?.runs[index];
  const read = (dict: Record<string, unknown>, key: string) =>
    format(key, dict[key]);
  return (
    <div className="sig-evidence">
      <div className="sig-row">
        <div>
          <small>
            {row.requirement} · {row.name}
          </small>
          <h3>
            {row.amount
              ? cost(row.amount) + " transfer"
              : "Virtual receipt delivery"}
          </h3>
        </div>
        <label>
          Attempt
          <select
            value={index}
            onChange={(e) => setIndex(Number(e.target.value))}
          >
            {row.outcomes.map((outcome, n) => (
              <option key={n} value={n}>
                {n + 1} · {outcome}
              </option>
            ))}
          </select>
        </label>
      </div>
      {"arrival" in run && (
        <p>
          Arrival {run.arrival} ms ·{" "}
          {before && before.runs[index] && "deadline" in before.runs[index]
            ? before.revision +
              " wait " +
              before.runs[index].deadline +
              " ms · "
            : ""}
          {row.revision} wait {run.deadline} ms
        </p>
      )}
      <div className="sig-proof">
        {Object.keys(run.expected).map((key) => {
          const expected = read(run.expected, key),
            actual = read(run.actual, key);
          const old = prior && read(prior.actual, key);
          return (
            <div key={key}>
              <b>{key === "statuses" ? "HTTP" : key}</b>
              <div>
                <span>Expected</span>
                {expected}
              </div>
              {before && (
                <div className={old !== expected ? "sig-miss" : ""}>
                  <span>{before.revision}</span>
                  {old}
                </div>
              )}
              <div className={actual !== expected ? "sig-miss" : ""}>
                <span>{row.revision}</span>
                {actual}
              </div>
            </div>
          );
        })}
      </div>
      <p className="sig-file">
        {before && before.source !== row.source && (
          <>
            {before.revision} · <code>{before.source}</code> →{" "}
          </>
        )}
        {row.revision} · <code>{row.source}</code>
      </p>
    </div>
  );
}

export function Stability({ base, target }: Pair) {
  const mixed = target.tests.filter((t) => t.label === "Intermittent");
  const [active, select] = useState(
    mixed[0] ??
      target.tests.find((t) => t.label === "Failed") ??
      target.tests[0],
  );
  return (
    <section className="sig-stability sig-pad">
      <small>Same revision · Same test · Controlled environment</small>
      <h2>
        {mixed.length
          ? mixed.length + " intermittent test"
          : "No intermittent tests observed"}
      </h2>
      <p>
        F means fail. P means pass. A switch is a change between consecutive
        outcomes. Choose a test to see the actual results.
      </p>
      <div className="sig-reruns">
        {target.tests.map((t) => (
          <button
            key={t.id}
            aria-pressed={active === t}
            onClick={() => select(t)}
          >
            <b>{t.name}</b>
            <span className="sig-sequence">
              {t.outcomes.map((v, i) => (
                <span key={i} className={v === "pass" ? "sig-ok" : "sig-bad"}>
                  {v === "pass" ? "P" : "F"}
                </span>
              ))}
            </span>
            <span>{t.switches} switches</span>
            <Badge label={t.label} />
          </button>
        ))}
      </div>
      <Evidence key={active.id} row={active} />
      <p className="sig-note">
        Receipt timing uses a fixed schedule of 18, 47, 26, 62 and 38 ms. A{" "}
        {target.deadline} ms deadline produces{" "}
        {target.tests.find((t) => t.id === "receipt")!.failures} misses. Mixed
        outcomes are a signal to investigate. Five attempts cannot establish a
        production flake rate.
      </p>
      <a href={url("failures", { base, target })}>
        Group the failures
        <ArrowRight />
      </a>
    </section>
  );
}

export function Failures({ base, target }: Pair) {
  const [index, select] = useState(0);
  const [test, choose] = useState("");
  const group = target.groups[index];
  if (!group)
    return (
      <section className="sig-failures sig-pad">
        <small>Assertion signatures · {target.id}</small>
        <h2>
          <CheckCircle2 />
          No failing assertions
        </h2>
        <p>
          All attempts in {target.id} passed. Select R3 to inspect three
          different failure signatures.
        </p>
        <a href={url("failures", { base: target, target: history[2] })}>
          Inspect R3
          <ArrowRight />
        </a>
      </section>
    );
  const cases = target.tests.filter((t) => group.tests.includes(t.id));
  const row = cases.find((t) => t.id === test) ?? cases[0];
  const count = target.groups.reduce((n, g) => g.members.length + n, 0);
  return (
    <div className="sig-failures">
      <section className="sig-pad">
        <small>Failure clusters · {target.id}</small>
        <h2>
          {count} failed attempts · {target.groups.length}{" "}
          {target.groups.length === 1 ? "signature" : "signatures"}
        </h2>
        <p>
          Groups match on failed assertions and observed behavior. A shared
          signature can have more than one cause.
        </p>
        <div className="sig-clusters">
          {target.groups.map((g, i) => (
            <button
              key={g.signature}
              aria-pressed={index === i}
              onClick={() => {
                select(i);
                choose("");
              }}
            >
              <b>{g.name}</b>
              <span>
                {g.members.length} attempts · {g.tests.length}{" "}
                {g.tests.length === 1 ? "test" : "tests"}
              </span>
            </button>
          ))}
        </div>
        <div className="sig-grid">
          <div className="sig-analysis">
            <small>First observed · {group.first}</small>
            <h3>{group.name}</h3>
            <p>Failed assertions · {group.fields.join(", ")}</p>
            <b>Possible cause</b>
            <p>{group.hypothesis}</p>
            <b>How to test it</b>
            <p>{group.experiment}</p>
            {group.previous && (
              <a
                href={url("compare", {
                  base: history.find((r) => r.id === group.previous)!,
                  target: history.find((r) => r.id === group.first)!,
                })}
              >
                Compare {group.previous} and {group.first}
                <ArrowRight />
              </a>
            )}
          </div>
          <div>
            <label>
              Test evidence
              <select value={row.id} onChange={(e) => choose(e.target.value)}>
                {cases.map((t) => (
                  <option value={t.id} key={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>
            <Evidence
              key={group.signature + row.id}
              row={row}
              focus={group.members.find((m) => m.test === row.id)!.attempt - 1}
            />
          </div>
        </div>
      </section>
      <p className="sig-note">
        First observed refers to the start of the current uninterrupted sequence
        in this six-commit history. The comparison shows when the symptom first
        appears. A direct experiment is still needed to establish causality.
      </p>
      <a href={url("stability", { base, target })}>
        Inspect rerun history
        <ArrowRight />
      </a>
    </div>
  );
}
