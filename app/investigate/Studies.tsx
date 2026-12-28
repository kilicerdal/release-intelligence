import { useState } from "react";
import git from "../../evaluation/v10/history/report.json";
import suite from "../../evaluation/v10/suites/report.json";
import recovery from "../../evaluation/v10/systems/report.json";
import { usd } from "../release";

export function History() {
  const { bisect, merge, historical } = git;
  const [point, step] = useState(0),
    [caseId, choose] = useState(0),
    [sequence, select] = useState(0);
  const [wallet, w] = useState(true),
    [portal, p] = useState(true),
    [guard, g] = useState(false);
  const row = historical.cases[caseId],
    trial = bisect.steps[point];
  const run = merge.flags.find((x) => x.a === wallet && x.b === portal)!;
  const flags = guard ? run.guarded : run;
  const deploy = merge.deployments[sequence];
  return (
    <>
      <section className="ix-panel">
        <div className="ix-label">Git bisection · Controlled repository</div>
        <h2>Where did the extra cent enter?</h2>
        <p>
          Move through the measured search of {bisect.count} commits. The probe
          checks whether the refund rule allows one cent above the original
          amount.
        </p>
        <div className="ix-actions">
          {bisect.steps.map((x, i) => (
            <button
              className="ix-chip"
              key={i}
              aria-pressed={i === point}
              onClick={() => step(i)}
            >
              #{x.index}
            </button>
          ))}
        </div>
        <div className="ix-result" aria-live="polite">
          <b>
            Probe {point + 1} of {bisect.steps.length} · Commit {trial.index} ·{" "}
            {trial.status}
          </b>
          <code>{trial.commit}</code>
        </div>
        <details>
          <summary>Reveal the first failing commit and line</summary>
          <p>
            Commit {bisect.culpritIndex} · {bisect.path} · Line {bisect.line}.
            Reverting this change restored the expected outcome in the synthetic
            test.
          </p>
          <pre tabIndex={0}>
            {[
              "Parent " + bisect.parent,
              "− " + bisect.before,
              "First failure " + bisect.firstBad,
              "+ " + bisect.after,
            ].join("\n")}
          </pre>
          <p>Rebuild the reproduction package from a checkout.</p>
          <pre tabIndex={0}>
            .venv/bin/python -m assurance.history bundle --out
            .local/history.zip
          </pre>
        </details>
      </section>
      <section className="ix-panel">
        <div className="ix-label">
          Real TypeScript revisions · {historical.repo}
        </div>
        <h2>Three regressions from project history</h2>
        <p>
          Focused Chromium reproductions on isolated pages using source excerpts
          from actual commits. These observations cover the selected code paths.
        </p>
        <label>
          Historical defect
          <select
            value={caseId}
            onChange={(e) => choose(Number(e.target.value))}
          >
            {historical.cases.map((r, i) => (
              <option key={r.id} value={i}>
                {r.title}
              </option>
            ))}
          </select>
        </label>
        <strong>{row.requirement}</strong>
        <p>{row.path}</p>
        <div className="ix-cards">
          {row.checks.map((c) => (
            <div key={c.role}>
              <small>
                {c.role} · {c.commit.slice(0, 8)}
              </small>
              <b className={c.status === "PASS" ? "ix-good" : "ix-bad"}>
                {c.status}
              </b>
              <p>{c.observation}</p>
              <details>
                <summary>Original check</summary>
                <p>{c.original}</p>
                <code>{c.commit}</code>
              </details>
            </div>
          ))}
        </div>
        <p>
          All nine comparisons · {historical.falseApprovals} false approvals ·{" "}
          {historical.falseRejections} false rejections ·{" "}
          {historical.unresolved} unresolved.
        </p>
      </section>
      <div className="ix-grid">
        <section className="ix-panel">
          <h2>Two green branches, one failed merge</h2>
          <p>
            Both features refund the same $100. Select the active channels and
            check the recorded merge controls.
          </p>
          <div className="ix-actions">
            {merge.branches.map((b) => (
              <span className="ix-badge" key={b.name}>
                {b.name} · {b.status}
              </span>
            ))}
          </div>
          <label className="ix-check">
            <input
              type="checkbox"
              checked={wallet}
              onChange={(e) => w(e.target.checked)}
            />{" "}
            Wallet · $60
          </label>
          <label className="ix-check">
            <input
              type="checkbox"
              checked={portal}
              onChange={(e) => p(e.target.checked)}
            />{" "}
            Portal · $50
          </label>
          <label className="ix-check">
            <input
              type="checkbox"
              checked={guard}
              onChange={(e) => g(e.target.checked)}
            />{" "}
            Enforce shared refund limit
          </label>
          <div className="ix-result" aria-live="polite">
            <b>
              {usd(flags.actual)} credited · {flags.status}
            </b>
            {flags.receipts.map((x) => (
              <span key={x.channel}>
                {x.channel} · HTTP {x.status} · {usd(x.credit)}
              </span>
            ))}
          </div>
        </section>
        <section className="ix-panel">
          <h2>Deployment sequence</h2>
          <label>
            Rollout order
            <select
              value={sequence}
              onChange={(e) => select(Number(e.target.value))}
            >
              {merge.deployments.map((x, i) => (
                <option key={i} value={i}>
                  {x.order}
                </option>
              ))}
            </select>
          </label>
          {deploy.states.map((s, i) => (
            <div className="ix-line" key={i}>
              <span>
                {i + 1} · {s.installed}
              </span>
              <b>
                {s.status} · {usd(s.actual)}
              </b>
            </div>
          ))}
          <p>
            Peak excess · <strong>{usd(deploy.excessCents)}</strong>. Each step
            tests a fresh order. A later guard cannot undo an earlier
            overpayment.
          </p>
        </section>
      </div>
    </>
  );
}

export function Integrity() {
  const { native, shards, timing, quality } = suite;
  const [choice, set] = useState(1),
    [caseId, change] = useState(0);
  const row = shards[choice],
    check = native.cases[caseId];
  return (
    <>
      <div className="ix-grid">
        <section className="ix-panel">
          <div className="ix-label">Parallel builds</div>
          <h2>Can you trust the green run?</h2>
          <p>
            Each shard must contribute exactly its assigned tests, with matching
            revision, attempt and environment.
          </p>
          <label>
            Execution evidence
            <select
              value={choice}
              onChange={(e) => set(Number(e.target.value))}
            >
              {shards.map((s, i) => (
                <option key={i} value={i}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <div className="ix-result" aria-live="polite">
            <b>
              {row.decision} · {row.unique} unique of {row.expected} expected
            </b>
            <span>{row.observed} rows received</span>
            {row.issues.map((s, i) => (
              <span key={i}>{s}</span>
            ))}
          </div>
          <details>
            <summary>Inventory fingerprints</summary>
            <pre tabIndex={0}>{row.planDigest + "\n" + row.reportDigest}</pre>
          </details>
        </section>
        <section className="ix-panel">
          <div className="ix-label">Native generated tests</div>
          <h2>{native.executions} executions</h2>
          <p>
            {native.languages.join(" · ")}. A generated test must expose the
            intended assertion and pass on the repair.
          </p>
          <label>
            Scenario
            <select
              value={caseId}
              onChange={(e) => change(Number(e.target.value))}
            >
              {native.cases.map((x, i) => (
                <option key={i} value={i}>
                  {x.key} · {usd(x.amountCents)}
                </option>
              ))}
            </select>
          </label>
          <div className="ix-line">
            <span>Assertion</span>
            <strong>{check.assertion}</strong>
          </div>
          <div className="ix-line">
            <span>{check.detected ? "Fault detected" : "Missed"}</span>
            <strong>
              {check.repaired ? "Repair passed" : "Repair failed"}
            </strong>
          </div>
          <details>
            <summary>Compare observed and expected</summary>
            <pre tabIndex={0}>
              {JSON.stringify(
                { observed: check.actual, expected: check.expected },
                null,
                2,
              )}
            </pre>
          </details>
        </section>
      </div>
      <section className="ix-panel">
        <h2>Keep the checks that detect the fault</h2>
        <p>
          In the measured suite, {quality.recommended} of {quality.tested} pairs
          preserve the same demonstrated fault coverage across three languages.
          Check the recommendation before removing a test.
        </p>
        <details>
          <summary>Weak checks and redundant copies</summary>
          <pre tabIndex={0}>
            {JSON.stringify(
              { weak: quality.weak, coveredBy: quality.coveredBy },
              null,
              2,
            )}
          </pre>
        </details>
      </section>
      <section className="ix-panel">
        <div className="ix-label">Local median · {timing.trials} trials</div>
        <h2>What would a faster run miss?</h2>
        <p>
          Recorded payment probe timings. Cold and warm measurements come from{" "}
          {timing.hardware}. Default policy · {timing.default}.
        </p>
        <div className="ix-cards">
          {timing.profiles.map((row) => (
            <div key={row.name}>
              <small>
                {row.name} · {row.tests} tests
              </small>
              <b>{row.missed} missed faults</b>
              <p>
                Cold {row.coldMs} ms
                <br />
                Warm {row.warmMs} ms
              </p>
              <span>{row.escapes.join(", ") || "No seeded escapes"}</span>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

export function Resilience() {
  const { schedules, identity, migrations, services } = recovery;
  const [m, set] = useState(1),
    [s, select] = useState(1),
    [credit, inspect] = useState(0);
  const migration = migrations[m],
    service = services[s],
    sample = identity.scenarios[credit];
  return (
    <>
      <div className="ix-grid">
        <section className="ix-panel">
          <div className="ix-label">PostgreSQL · Migration rehearsal</div>
          <h2>What changed in stored records?</h2>
          <label>
            Migration
            <select value={m} onChange={(e) => set(Number(e.target.value))}>
              {migrations.map((x, i) => (
                <option value={i} key={i}>
                  {x.name}
                </option>
              ))}
            </select>
          </label>
          <div className="ix-result" aria-live="polite">
            <b>
              {migration.verdict} · {migration.changedRows} of {migration.rows}{" "}
              rows changed
            </b>
            {migration.risks.map((x, i) => (
              <span key={i}>{x}</span>
            ))}
            <span>
              Default {migration.beforeDefault} → {migration.afterDefault}
            </span>
          </div>
          <p>
            {migration.downRestored
              ? "Inverse migration restored the data."
              : "Inverse migration alone was insufficient."}{" "}
            {migration.restored
              ? "Original schema and records verified."
              : "Recovery incomplete."}
          </p>
          <details>
            <summary>Inspect schema and row differences</summary>
            <pre tabIndex={0}>
              {JSON.stringify(
                { columns: migration.columns, rows: migration.changes },
                null,
                2,
              )}
            </pre>
          </details>
        </section>
        <section className="ix-panel">
          <div className="ix-label">Recorded service interruption</div>
          <h2>Did retry move money twice?</h2>
          <label>
            Interrupt at
            <select value={s} onChange={(e) => select(Number(e.target.value))}>
              {services.map((r, i) => (
                <option key={i} value={i}>
                  {r.interruption}
                </option>
              ))}
            </select>
          </label>
          {(
            [
              ["Interrupted", service.before],
              ["Restart", service.restart],
              ["Recovered", service.after],
              ["Redelivered", service.redelivery],
            ] as const
          ).map(([title, v]) => (
            <div key={title} className="ix-line">
              <span>{title}</span>
              <strong>
                {v.debits} debit · {v.credits} credit · {v.pending} pending
              </strong>
            </div>
          ))}
          <p>
            {service.converged ? "Converged" : "Unresolved"} · Sender{" "}
            {usd(service.after.senderCents)} · Receiver{" "}
            {usd(service.after.receiverCents)}
          </p>
        </section>
      </div>
      <div className="ix-grid">
        <section className="ix-panel">
          <h2>Legal write orders</h2>
          <p>
            {schedules.orders} schedules, repeated {schedules.repeats} times.{" "}
            {schedules.rejected} candidate violations and {schedules.repaired}{" "}
            repair matches.
          </p>
          {schedules.cases.map((item) => (
            <div className="ix-line" key={item.name}>
              <span>{item.name}</span>
              <strong>
                {item.unsafe} / {item.permutations} unsafe
              </strong>
            </div>
          ))}
          <details>
            <summary>Reproduce a minimal failure</summary>
            <pre tabIndex={0}>
              .venv/bin/python -m assurance.systems schedule 6000 5000 1000
              --order CBA
            </pre>
          </details>
        </section>
        <section className="ix-panel">
          <h2>Same amount, different ownership</h2>
          <label>
            Identity check
            <select
              value={credit}
              onChange={(e) => inspect(Number(e.target.value))}
            >
              {identity.scenarios.map((row, i) => (
                <option key={i} value={i}>
                  {row.name}
                </option>
              ))}
            </select>
          </label>
          <div className="ix-result">
            <strong>{sample.status}</strong>
            {sample.detail}
          </div>
          <details>
            <summary>Original posting ledger</summary>
            <pre tabIndex={0}>{JSON.stringify(identity.journal, null, 2)}</pre>
          </details>
        </section>
      </div>
    </>
  );
}
