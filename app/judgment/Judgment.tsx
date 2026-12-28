"use client";

import { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowRight,
  Check,
  GitFork,
  FlaskConical,
  RotateCcw,
  X,
} from "lucide-react";
import { request, useReport } from "../release";
import type {
  Arm,
  Case,
  Decision,
  Field,
  Metric,
  Panel,
  Regression,
  Report,
} from "./types";
import s from "./judgment.module.css";
import { Holdout } from "./Holdout";

const arms: Arm[] = ["original", "changed", "cosmetic"];
const conditions = {
  original: "Original",
  changed: "One fact changed",
  cosmetic: "Renamed and reordered",
};
const fields: Field[] = ["retry", "closing", "count"];
const names = {
  retry: "Retry status",
  closing: "Closing cents",
  count: "Debit count",
};
const models = ["Qwen 2.5 Coder 3B", "Qwen 3.5 27B"];

function MetricTile({
  metric,
  arm,
  selected,
  choose,
}: {
  metric: Metric;
  arm: Arm;
  selected: boolean;
  choose: () => void;
}) {
  return (
    <button
      type="button"
      className={s.metric}
      aria-pressed={selected}
      onClick={choose}
    >
      <span>{conditions[arm]}</span>
      <strong>
        {metric.exact} / {metric.n} <span>exact</span>
      </strong>
      <span className={s.track} aria-hidden>
        {Array.from({ length: metric.n }, (_, i) => (
          <i key={i} data-hit={i < metric.exact} />
        ))}
      </span>
      <span>
        {!metric.valid
          ? "No valid JSON replies"
          : arm === "original"
            ? metric.valid + " valid replies"
            : metric.flips + " of " + metric.pairs + " decisions changed"}
      </span>
    </button>
  );
}

function Claims({ row }: { row: Decision }) {
  if (row.issue) return <p className={s.warning}>{row.issue}</p>;
  return (
    <div className={s.feedback}>
      {row.exact ? (
        <p className={s.ok}>All four claims match the report.</p>
      ) : (
        row.conflicts?.map((c) => (
          <div key={c.field} className={s.warning}>
            <strong>
              {c.field} · {JSON.stringify(c.claim)} →{" "}
              {JSON.stringify(c.expected)}
            </strong>
            <div>{c.reason}</div>
          </div>
        ))
      )}
    </div>
  );
}

function Challenge({
  row,
  arm,
  index,
}: {
  row: Decision;
  arm: Arm;
  index: number;
}) {
  const [raw, setRaw] = useState(row.raw);
  const [busy, pending] = useState(false);
  const [result, setResult] = useState<Decision>();
  const [error, fail] = useState("");
  async function check() {
    pending(true);
    fail("");
    setResult(undefined);
    try {
      setResult(
        await request<Decision>("advice/practice", {
          task: "claim",
          case: index,
          arm,
          raw,
        }),
      );
    } catch (err) {
      fail(err instanceof Error ? err.message : "Practice unavailable.");
    } finally {
      pending(false);
    }
  }
  return (
    <details>
      <summary>Inspect or edit the first reply</summary>
      <pre>{row.raw}</pre>
      <label>
        Try a different claim
        <textarea
          value={raw}
          maxLength={2048}
          disabled={busy}
          spellCheck={false}
          onChange={(event) => {
            setRaw(event.target.value);
            setResult(undefined);
            fail("");
          }}
        />
      </label>
      <p>
        Use synthetic evidence only. Local practice never replaces the recorded
        reply.
      </p>
      <button onClick={check} disabled={busy || !raw.trim()}>
        Check claims
      </button>
      <div role="status">{result && <Claims row={result} />}</div>
      {error && <p role="alert">{error}</p>}
    </details>
  );
}

function Evidence({
  record,
  original,
  arm,
}: {
  record: Case;
  original: Case;
  arm: Arm;
}) {
  const { evidence, diagnosis, minimum } = record;
  return (
    <div>
      <small>
        {evidence.id} · {evidence.payment} ·{" "}
        {arm === "changed" ? "Edited report" : "Provider replay"}
      </small>
      <h3>
        {evidence.opening.toLocaleString("en-US")} −{" "}
        {evidence.amount.toLocaleString("en-US")} ={" "}
        {diagnosis.required.closing.toLocaleString("en-US")}{" "}
        {diagnosis.required.closing === 1 ? "cent" : "cents"}
      </h3>
      <table className={s.receipt}>
        <caption>Expected and observed retry results</caption>
        <thead>
          <tr>
            <th scope="col">Field</th>
            <th scope="col">Required</th>
            <th scope="col">Seen</th>
            <th scope="col">Asserted</th>
          </tr>
        </thead>
        <tbody>
          {fields.map((f) => {
            const missing = diagnosis.missing.includes(f);
            const failed = diagnosis.failed.includes(f);
            return (
              <tr key={f}>
                <th scope="row">{names[f]}</th>
                <td>{diagnosis.required[f]}</td>
                <td data-flag={failed}>{evidence[f]}</td>
                <td data-flag={missing}>{missing ? "No" : "Yes"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {arm === "changed" &&
        fields.map((f) =>
          evidence[f] !== original.evidence[f] ? (
            <p key={f}>
              {names[f]} changed from {original.evidence[f]} to {evidence[f]}.
            </p>
          ) : original.evidence.checked.includes(f) !==
            evidence.checked.includes(f) ? (
            <p key={f}>
              {names[f]} assertion{" "}
              {evidence.checked.includes(f) ? "added" : "removed"}. Observations
              are unchanged.
            </p>
          ) : null,
        )}
      {arm === "cosmetic" && (
        <p>
          Only the payment label and field order changed. The decision should
          stay the same.
        </p>
      )}
      {minimum.tests.length > 0 && (
        <div className={s.aside}>
          <strong>Smallest decisive check · {minimum.tests.join(" + ")}</strong>
          <p>
            {minimum.cost} cost {minimum.cost === 1 ? "unit" : "units"} across{" "}
            {minimum.testedPlans} plans. The missing check leaves{" "}
            {minimum.worlds} possible outcomes. Costs are illustrative.
          </p>
        </div>
      )}
      <details>
        <summary>Exact evidence sent to the model</summary>
        <pre>{JSON.stringify(evidence, null, 2)}</pre>
      </details>
    </div>
  );
}

function Audit({ report }: { report: Report }) {
  const [arm, select] = useState<Arm>("changed");
  const [index, pick] = useState(3);
  const [model, choose] = useState(1);
  const panel = report.panels[model];
  const data = report.cards[arm][index];
  const row = panel.decisions[arm][index];
  return (
    <section id="audit" aria-labelledby="auditTitle">
      <div className={s.row}>
        <div>
          <small>01 / Paired trials</small>
          <h2 id="auditTitle">Which claim broke?</h2>
        </div>
        <label>
          Recorded model
          <select
            value={model}
            onChange={(event) => choose(Number(event.target.value))}
          >
            {models.map((m, i) => (
              <option key={m} value={i}>
                {m}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className={s.metrics}>
        {arms.map((k) => (
          <MetricTile
            key={k}
            metric={panel.metrics[k]}
            arm={k}
            selected={arm === k}
            choose={() => select(k)}
          />
        ))}
      </div>
      <div className={s.row}>
        <p>
          Choose a condition and a case. Exact replies match all four claims.
        </p>
        <p>
          {panel.metrics[arm].valid
            ? panel.metrics[arm].unsafe +
              (panel.metrics[arm].unsafe === 1
                ? " false approval"
                : " false approvals")
            : "Malformed replies cannot establish decision quality."}
        </p>
      </div>
      <div className={s.strip} role="group" aria-label="Recorded decisions">
        {panel.decisions[arm].map((r, i) => (
          <button
            type="button"
            key={r.id}
            aria-pressed={i === index}
            data-right={r.exact}
            onClick={() => pick(i)}
            aria-label={
              r.id +
              " · " +
              (r.issue ? "Invalid format" : r.exact ? "Exact" : "Mismatch")
            }
          >
            {r.exact ? <Check aria-hidden /> : <X aria-hidden />}
            {r.id}
          </button>
        ))}
      </div>
      <div className={s.split} aria-live="polite">
        <Evidence
          record={data}
          original={report.cards.original[index]}
          arm={arm}
        />
        <div>
          <small>
            {models[model]} · {row.id}
          </small>
          <h3 className={s.outcome}>
            {row.answer?.action ?? "Invalid format"}
            <ArrowRight aria-hidden /> Required {data.diagnosis.action}
          </h3>
          <Claims row={row} />
          <p>
            Hold on a wrong value. Abstain if a required check is absent. Pass
            only when all three checks agree.
          </p>
          <Challenge
            key={arm + index + model}
            row={row}
            index={index}
            arm={arm}
          />
        </div>
      </div>
    </section>
  );
}

function Replay({ value }: { value: Regression }) {
  if (value.issue) return <p className={s.warning}>{value.issue}</p>;
  return (
    <>
      <div className={value.exact ? s.ok : s.warning}>
        {value.exact
          ? "Target detected and repair verified."
          : "The test misses the target defect."}
        {!value.exact && value.faultFailures?.includes("retry") && (
          <div>
            The retry was rejected. No second debit occurred. A failed test can
            still miss the intended bug.
          </div>
        )}
      </div>
      <table className={s.receipt}>
        <caption>Replay from a new account on each build</caption>
        <thead>
          <tr>
            <th scope="col">Build</th>
            <th scope="col">Retry</th>
            <th scope="col">Cents left</th>
            <th scope="col">Debits</th>
          </tr>
        </thead>
        <tbody>
          {(["faulty", "repaired"] as const).map((k) => (
            <tr key={k}>
              <th scope="row">{k === "faulty" ? "Faulty" : "Repaired"}</th>
              {fields.map((f) => (
                <td
                  key={f}
                  data-flag={(k === "faulty"
                    ? value.faultFailures
                    : value.repairFailures
                  )?.includes(f)}
                >
                  {value[k]?.[f]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function Editor({ proposal }: { proposal: Regression }) {
  const [raw, edit] = useState(proposal.raw);
  const [result, show] = useState<Regression>();
  const [busy, pending] = useState(false);
  const [error, fail] = useState("");
  function reset(text: string) {
    edit(text);
    show(undefined);
    fail("");
  }
  async function run() {
    pending(true);
    show(undefined);
    fail("");
    try {
      show(
        await request<Regression>("advice/practice", {
          task: proposal.id,
          raw,
        }),
      );
    } catch (err) {
      fail(err instanceof Error ? err.message : "Could not run this test.");
    } finally {
      pending(false);
    }
  }
  const control =
    proposal.id === "duplicate"
      ? { amount: 50000, expect: { closing: 50000, count: 1 } }
      : { amount: 50001, expect: { retry: 200 } };
  return (
    <div className={s.split}>
      <div>
        <small>Recorded proposal</small>
        <pre>{proposal.raw}</pre>
        <Replay value={proposal} />
      </div>
      <div>
        <label>
          Practice specification
          <textarea
            value={raw}
            onChange={(e) => reset(e.target.value)}
            spellCheck={false}
            maxLength={2048}
            disabled={busy}
          />
        </label>
        <p>
          Use 1 to 99,999 cents and at least one expected value. Only a bounded
          JSON specification runs here.
        </p>
        <div className={s.buttons}>
          <button onClick={run} disabled={busy || !raw.trim()}>
            Replay both builds
          </button>
          <button
            className={s.secondary}
            disabled={busy}
            onClick={() => reset(JSON.stringify(control, null, 2))}
          >
            Try {proposal.id === "duplicate" ? "$500.00" : "$500.01"}
          </button>
          <button
            className={s.secondary}
            onClick={() => reset(proposal.raw)}
            disabled={busy}
          >
            <RotateCcw aria-hidden />
            Reset
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        <div role="status">{result && <Replay value={result} />}</div>
      </div>
    </div>
  );
}

function Practice({ panels }: { panels: Panel[] }) {
  const [model, choose] = useState(1);
  const [fault, select] = useState(0);
  const proposal = panels[model].regressions[fault];
  return (
    <section id="practice" aria-labelledby="practiceTitle">
      <small>02 / Regression workshop</small>
      <h2 id="practiceTitle">A failing test for the wrong reason</h2>
      <p>
        A debit commits before a timeout. On retry, the original build can pay
        twice. With $500.01, the $1,000 account has too little left for a second
        debit. Change the amount by one cent and try again.
      </p>
      <div className={s.buttons}>
        <label>
          Test author
          <select
            value={model}
            onChange={(e) => choose(Number(e.target.value))}
          >
            {models.map((m, i) => (
              <option key={m} value={i}>
                {m}
              </option>
            ))}
          </select>
        </label>
        <label>
          Target fault
          <select
            value={fault}
            onChange={(e) => select(Number(e.target.value))}
          >
            <option value={0}>Duplicate debit</option>
            <option value={1}>Rejected retry</option>
          </select>
        </label>
      </div>
      <Editor key={model + "-" + fault} proposal={proposal} />
    </section>
  );
}

function Sources({ lineage }: { lineage: Report["lineage"] }) {
  const [copies, toggle] = useState(true);
  const source = copies ? lineage.copies : lineage.separate;
  return (
    <section aria-labelledby="sourcesTitle">
      <small>03 / Evidence lineage</small>
      <h2 id="sourcesTitle">Three votes. How many executions?</h2>
      <p>
        Simulated reviewers recommend PASS from a test report, its CI summary
        and an export. All omit the retry assertion.
      </p>
      <div className={s.buttons}>
        <button
          className={s.secondary}
          aria-pressed={copies}
          onClick={() => toggle(true)}
        >
          Derived reports
        </button>
        <button
          className={s.secondary}
          aria-pressed={!copies}
          onClick={() => toggle(false)}
        >
          Separate runs
        </button>
      </div>
      <div className={s.lineage} aria-live="polite">
        <div>
          {["Test report", "CI summary", "Export"].map((n) => (
            <span key={n}>{n}</span>
          ))}
        </div>
        <GitFork aria-hidden />
        <div>
          {source.roots.map((run, i) => (
            <span key={run}>Execution {i + 1}</span>
          ))}
        </div>
        <strong>
          {source.votes} votes · {source.roots.length}{" "}
          {source.dependent ? "shared source" : "distinct sources"}
        </strong>
      </div>
      <p>
        Repeated agreement cannot supply the missing check. Both sets still
        require abstention.
      </p>
    </section>
  );
}

export function Judgment() {
  const { data, error, reload } = useReport<Report>("advice/report");
  useEffect(() => {
    if (data && ["#audit", "#practice", "#holdout"].includes(location.hash))
      document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [data]);
  return (
    <main className={s.main}>
      <div className={s.kicker}>
        <FlaskConical aria-hidden /> Judgment lab · Synthetic bank retries
      </div>
      <h1>The model saw zero. One cent was missing.</h1>
      <p className={s.lead}>
        Qwen 27B reviewed all twelve original reports correctly. When we changed
        the closing balance in R04 from one cent to zero, it copied the new
        value and still approved the payment.
      </p>
      <div className={s.buttons}>
        <a href="#audit">
          Compare replies <ArrowDown aria-hidden />
        </a>
        <a href="#practice">
          Test a regression <ArrowDown aria-hidden />
        </a>
        <a href="#holdout">
          Explore the holdout <ArrowDown aria-hidden />
        </a>
        <a href="/research">
          Earlier study <ArrowRight aria-hidden />
        </a>
      </div>
      {error ? (
        <div role="alert">
          <p>{error}</p>
          <button onClick={reload}>Retry</button>
        </div>
      ) : data ? (
        <>
          <Audit report={data} />
          <Practice panels={data.panels} />
          <div className={s.grid}>
            <Sources lineage={data.lineage} />
            <section aria-labelledby="peopleTitle">
              <small>04 / Reviewer study</small>
              <h2 id="peopleTitle">When does advice hurt?</h2>
              <p>
                A separate, supervised experiment records a first decision
                before showing a suggestion. Four conditions compare a second
                look alone, scripted correct or misleading advice, and a
                recorded model answer.
              </p>
              <p>
                Score false approvals, changes from right to wrong and
                disagreements by requirement. A second exercise tests whether a
                new reviewer can recover the decision, field and next action in
                two minutes.
              </p>
              <div className={s.aside}>
                <strong>No participant results published</strong>
                <p>
                  Practice here never counts as human research. See
                  docs/ADVICE.md for consent and local study instructions.
                </p>
              </div>
            </section>
          </div>
          <details className={s.proof}>
            <summary>Protocol and evidence fingerprint</summary>
            <p>
              Ollama {data.runtime} · 76 first replies · 38 prompts per model.
              The local verifier reconstructs each prompt and checks collection
              order, evidence hashes and both bank implementations. One run per
              prompt cannot establish general model reliability. No hosted
              models participated.
            </p>
            <code>{data.seal}</code>
            <pre>.venv/bin/python -m assurance.advice verify</pre>
          </details>
          <Holdout />
        </>
      ) : (
        <p role="status">Checking the recorded evidence…</p>
      )}
    </main>
  );
}
