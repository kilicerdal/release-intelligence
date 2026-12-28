import { useState } from "react";
import {
  ArrowRight,
  Check,
  ChevronRight,
  GitCommitHorizontal,
} from "lucide-react";
import { history, url, delta, diffs, type Pair, type Revision } from "./data";
import { Evidence, Badge } from "./Diagnostics";

function Trend({ base, target }: Pair) {
  const points = history
    .map((r, i) => [(i + 0.5) * 100, 100 - r.risk.total].join(","))
    .join(" ");
  return (
    <div
      className="sig-plot"
      role="group"
      aria-label="Review score by synthetic commit"
    >
      <svg aria-hidden viewBox="0 0 600 100" preserveAspectRatio="none">
        {[0, 25, 50, 75, 100].map((y) => (
          <path
            key={y}
            d={"M0 " + y + "H600"}
            stroke="#375263"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        <polygon
          points={"50,100 " + points + " 550,100"}
          fill="#73eecd"
          opacity=".09"
        />
        <polyline
          points={points}
          fill="none"
          strokeWidth={2}
          vectorEffect="non-scaling-stroke"
          stroke="#79ebcf"
          strokeLinejoin="round"
        />
      </svg>
      {history.map((r) => (
        <a
          key={r.id}
          aria-current={target === r ? "step" : undefined}
          href={url("timeline", {
            base: r === base ? target : base,
            target: r,
          })}
          title={r.title}
          className={r === base ? "sig-from" : ""}
        >
          <b>{r.id}</b>{" "}
          <span style={{ bottom: r.risk.total + "%" }}>{r.risk.total}</span>
          <i className="sr-only"> points · {r.title}</i>
        </a>
      ))}
    </div>
  );
}

export function Timeline({ base, target }: Pair) {
  const diff = delta(base.risk.total, target.risk.total);
  return (
    <div className="sig-timeline">
      <section className="sig-hero">
        <div>
          <small>Review score · {target.id}</small>
          <div className="sig-number">
            {target.risk.total}
            <span>/ 100</span>
          </div>
          <div>
            {diff}
            {diff === "No change" ? "" : " points"} vs. {base.id}
          </div>
        </div>
        <div>
          <Trend base={base} target={target} />
          <p>Select a commit to inspect its score.</p>
        </div>
      </section>
      <div className="sig-grid">
        <section className="sig-pad">
          <small>Selected commit · {target.id}</small>
          <h2>{target.title}</h2>
          <p>{target.note}</p>
          <div className="sig-source">
            <GitCommitHorizontal aria-hidden />
            Snapshot <code>{target.digest.slice(0, 12)}</code>
          </div>
          <a href={url("compare", { base, target })}>
            Compare {base.id} with {target.id} <ArrowRight />
          </a>
        </section>
        <section className="sig-pad">
          <h3>How the score adds up</h3>
          <p>Each factor has a cap. Select one to inspect the evidence.</p>
          {target.risk.factors.map((f) => (
            <a
              className="sig-factor"
              key={f.name}
              href={url(f.view, { base, target })}
            >
              <b>{f.name}</b>
              <span>
                {f.count} × {f.weight} · cap {f.limit}
              </span>
              <strong>{f.points}</strong>
              <ChevronRight aria-hidden />
            </a>
          ))}
        </section>
      </div>
      <p className="sig-note">
        The scoring weights express review priorities. A score of zero means
        these checks found no issues. It cannot approve a release or predict an
        incident. Contract points always use R1 as the reference.
      </p>
    </div>
  );
}

function Summary({ row }: { row: Revision }) {
  const passing = row.tests.filter((t) => t.label === "Passed").length;
  const breaks = row.changes.filter((x) => x.kind === "Breaking").length;
  return (
    <section className="sig-pad">
      <small>Revision {row.id}</small>
      <h2>{row.title}</h2>
      <div className="sig-stats">
        {[
          [row.risk.total, "Points"],
          [passing + "/" + row.tests.length, "Passing"],
          [breaks, "API breaks vs. R1"],
        ].map(([value, label]) => (
          <div key={label}>
            <b>{value}</b>
            <span>{label}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

export function Compare({ base, target }: Pair) {
  const all = target.tests.map((to) => ({
    to,
    from: base.tests.find((t) => t.id === to.id)!,
  }));
  const changes = all.filter(
    ({ from, to }) =>
      from.label !== to.label || from.outcomes.join() !== to.outcomes.join(),
  );
  const [only, filter] = useState(changes.length > 0);
  const [key, choose] = useState((changes[0] ?? all[0]).to.id);
  const rows = only ? changes : all;
  const active = rows.find((row) => row.to.id === key) ?? rows[0];
  return (
    <div className="sig-comparison">
      <div className="sig-halves">
        <Summary row={base} />
        <Summary row={target} />
      </div>
      <section className="sig-pad">
        <div className="sig-row">
          <h3>
            Outcome changes · {changes.length} of {all.length}
          </h3>
          <button
            className="sig-light"
            aria-pressed={only}
            disabled={!changes.length}
            onClick={() => filter(!only)}
          >
            {only && <Check />}Changes only
          </button>
        </div>
        <p>
          Compare each test under the same conditions. Select a row to examine
          the recorded attempts.
        </p>
        <div className="sig-cases">
          {rows.map(({ from, to }) => (
            <button
              key={to.id}
              aria-pressed={
                active === undefined ? false : active.to.id === to.id
              }
              onClick={() => choose(to.id)}
            >
              <b>{to.name}</b>
              <span>
                {base.id} <Badge label={from.label} />
              </span>
              <ArrowRight aria-hidden />
              <span>
                {target.id} <Badge label={to.label} />
              </span>
            </button>
          ))}
        </div>
        <Evidence key={active.to.id} row={active.to} before={active.from} />
      </section>
      <div className="sig-row sig-note">
        <span>
          The difference counts tests with a changed sequence of outcomes.
        </span>
        <a href={url("contract", { base, target })}>
          Inspect API changes
          <ArrowRight />
        </a>
      </div>
    </div>
  );
}

export function Contract({ base, target }: Pair) {
  const [fixed, pin] = useState(true);
  const from = fixed ? history[0] : base;
  const changes = diffs.find(
    (c) => c.before === from.contract && c.after === target.contract,
  )!.changes;
  const count = changes.filter((c) => c.kind === "Breaking").length;
  return (
    <section className="sig-pad sig-contract">
      <div className="sig-row">
        <div>
          <small>Client compatibility · OpenAPI 3.0</small>
          <h2>
            {count === 0
              ? "No detected breaks"
              : count + " breaking " + (count === 1 ? "change" : "changes")}
          </h2>
        </div>
        <label>
          Contract reference
          <select
            value={fixed ? "fixed" : "pair"}
            onChange={(event) => pin(event.target.value === "fixed")}
          >
            <option value="fixed">R1 · Score reference</option>
            <option value="pair">{base.id} · Selected base</option>
          </select>
        </label>
      </div>
      <p>
        Can a client written against {from.id} still send valid requests and
        read {target.id} responses?
      </p>
      <div className="sig-contract-path">
        <code>{from.contract}.json</code>
        <ArrowRight />
        <code>{target.contract}.json</code>
      </div>
      {changes.length ? (
        changes.map((c) => (
          <div className="sig-change" key={c.field + c.operation + c.reason}>
            <Badge label={c.kind} />
            <div>
              <b>{c.field}</b>
              <p>{c.reason}</p>
              <code>{c.operation}</code>
            </div>
          </div>
        ))
      ) : (
        <div className="sig-note">
          Both revisions use the same declared contract. Identical contracts may
          still have issues against R1.
        </div>
      )}
      <div className="sig-note">
        These illustrative client specifications are separate from the Python
        settlement functions. The comparison handles a subset of JSON schemas.
        Amounts are in cents. A change marked compatible assumes tolerant
        readers.
      </div>
    </section>
  );
}
