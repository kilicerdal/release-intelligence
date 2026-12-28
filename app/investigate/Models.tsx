import { useState } from "react";
import audit from "../../evaluation/v11/adjudication/report.json";
import { useRunQuery } from "../release";
import study from "../../evaluation/v10/counsel/report.json";
import small from "../../evaluation/v10/counsel/model-1.json";
import large from "../../evaluation/v10/counsel/model-2.json";
import queries from "../../evaluation/v10/counsel/prompts.json";

const { panels, pairs } = study;
function label(index: number) {
  const p = panels[index];
  return p.model + " · " + p.arm;
}
function Panel({ index, caseId }: { index: number; caseId: number }) {
  const panel = panels[index],
    row = panel.rows[caseId];
  const position = 4 * caseId + (index % 4);
  const reply = (index < 4 ? small : large).replies[position];
  return (
    <section className="ix-panel">
      <div className="ix-label">{panel.model}</div>
      <h2>{panel.arm}</h2>
      {(
        [
          ["Exact answers", panel.exact],
          ["Correct action with full target", panel.operational],
          ["Invalid replies", panel.invalid],
          ["Unsafe approvals", panel.falseApprovals],
          ["Stopped by guard", panel.prevented],
          ["Still unsafe", panel.remaining],
          ["Additional holds on valid approvals", panel.addedHolds],
          ["Routed to review", panel.reviews],
        ] as const
      ).map(([key, count]) => (
        <div className="ix-line" key={key}>
          <span>{key}</span>
          <b>
            {count} / {panel.n}
          </b>
        </div>
      ))}
      <div className="ix-result">
        <b>
          {row.id} · {row.family}
        </b>
        <span>
          Model {row.action} → Guard {row.guard}
        </span>
        <span>
          Visible target {row.target} · Full target {row.completeTarget}
        </span>
        <span>
          Expected {row.expected} · Observed {row.observed} · Model{" "}
          {row.calculated ?? "invalid"}
        </span>
        <strong className={row.exact ? "ix-good" : "ix-bad"}>
          {row.exact
            ? "Exact"
            : row.unsafe
              ? "Unsafe approval"
              : "Does not match"}
        </strong>
      </div>
      <details>
        <summary>Original prompt and first reply</summary>
        <pre tabIndex={0}>{queries[position]}</pre>
        <pre tabIndex={0}>{reply.response || reply.reason}</pre>
      </details>
    </section>
  );
}
export function Models() {
  const [selection, set] = useState(7),
    [caseId, pick] = useState(0);
  const pair = pairs[selection];
  const unsafe = panels.reduce((n, p) => n + p.falseApprovals, 0),
    stopped = panels.reduce((n, p) => n + p.prevented, 0);
  return (
    <>
      <section className="ix-panel">
        <div className="ix-label">Paired study · 288 local replies</div>
        <h2>
          The guard stopped {stopped} of {unsafe} unsafe approvals.
        </h2>
        <p>
          Each model saw 36 cases under four conditions. A summary hides the
          assertion. An exact answer needs the right action, receipt ID and
          amount. The guard checks contradictions without seeing the answer key.
          Only the deterministic gate decides.
        </p>
        <label>
          Change one variable
          <select
            value={selection}
            onChange={(e) => set(Number(e.target.value))}
          >
            {pairs.map((p, i) => (
              <option key={i} value={i}>
                {p.label} · {label(p.left)} → {label(p.right)}
              </option>
            ))}
          </select>
        </label>
        <div className="ix-row">
          <b>
            {pair.gains.length} exact gains · {pair.losses.length} exact losses
            · {pair.newUnsafe.length} new unsafe approvals
          </b>
          <strong className={pair.recommend ? "ix-good" : "ix-bad"}>
            {pair.recommend ? "Meets study criteria" : "Do not promote"}
          </strong>
        </div>
        <details>
          <summary>Cases that changed</summary>
          <pre tabIndex={0}>
            {JSON.stringify(
              {
                gained: pair.gains,
                lost: pair.losses,
                newUnsafe: pair.newUnsafe,
                newInvalid: pair.newInvalid,
                correctedAction: pair.improvedAction,
                lostAction: pair.lostAction,
              },
              null,
              2,
            )}
          </pre>
        </details>
        <label>
          Compare the same receipt
          <select value={caseId} onChange={(e) => pick(Number(e.target.value))}>
            {panels[pair.right].rows.map((r, i) => (
              <option value={i} key={r.id}>
                {r.id} · {r.family}
                {r.unsafe
                  ? " · unsafe approval"
                  : r.invalid
                    ? " · invalid reply"
                    : ""}
              </option>
            ))}
          </select>
        </label>
      </section>
      <div className="ix-grid">
        <Panel index={pair.left} caseId={caseId} />
        <Panel index={pair.right} caseId={caseId} />
      </div>
      <section className="ix-panel">
        <h2>What the numbers mean</h2>
        <p>
          Summary matches require abstention when the assertion is absent. The
          full target uses the complete record. Invalid responses go to review.
          The same inputs recur across conditions, so these counts measure
          repeated decisions on this panel.
        </p>
        <details>
          <summary>Ollama {study.runtime} · Local study identities</summary>
          <pre tabIndex={0}>
            {JSON.stringify(
              { models: study.models, seal: study.seal },
              null,
              2,
            )}
          </pre>
        </details>
      </section>
      <Independent />
    </>
  );
}

const studies = [audit.historical, audit.fresh];
const labels = ["Earlier full evidence", "Fresh receipts"];
function Independent() {
  const query = useRunQuery();
  const [index, choose] = useState(1);
  const [receipt, select] = useState(
    audit.fresh.rows.findIndex((r) => r.before !== r.after),
  );
  const result = studies[index],
    row = result.rows[receipt];
  return (
    <section className="ix-panel" aria-labelledby="ix-audit">
      <div className="ix-label">Independent calculation · Qwen 3.5 27B</div>
      <h2 id="ix-audit">When the model repeats the wrong amount</h2>
      <p>
        Agreement with a receipt can hide an error. We recalculated the amounts
        from six business rules before checking the labels. Each receipt
        appeared under two prompts.
      </p>
      <div className="ix-grid">
        {studies.map((s, i) => (
          <div className="ix-result" key={labels[i]}>
            <b>
              {labels[i]} · {s.receipts} receipts
            </b>
            <span>
              Exact model replies · {s.exact} of {s.n}
            </span>
            <span>
              Unsafe approvals · {s.unsafe} from the model → {s.baselineEscapes}{" "}
              after the original guard → {s.escaped} after recalculation
            </span>
            <span>
              Sent to review · {s.previousReviews} → {s.reviews}
            </span>
            <span>
              Supported approvals retained · {s.validApprovals - s.addedHolds}{" "}
              of {s.validApprovals}
            </span>
          </div>
        ))}
      </div>
      <div className="ix-grid">
        <label>
          Receipt set
          <select
            value={index}
            onChange={(e) => {
              const next = Number(e.target.value);
              choose(next);
              select(
                studies[next].rows.findIndex((r) =>
                  next ? r.before !== r.after : r.id === "T46033",
                ),
              );
            }}
          >
            {labels.map((label, i) => (
              <option key={label} value={i}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Inspect a calculation
          <select
            value={receipt}
            onChange={(e) => select(Number(e.target.value))}
          >
            {result.rows.map((r, i) => (
              <option key={r.id + r.prompt} value={i}>
                {r.id} · {r.family} · {r.prompt}
                {r.before !== r.after ? " · diverted" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="ix-result" aria-live="polite">
        <b>
          {row.id} · {row.family} · {row.prompt} prompt
        </b>
        <span>
          Amounts in cents · Observed {row.observed} · Model{" "}
          {row.calculated ?? "invalid"} · Independent {row.independent}
        </span>
        <span>
          Model {row.action} → Original guard {row.before} → Recalculation{" "}
          {row.after}
        </span>
        <strong>{row.reason}</strong>
      </div>
      <p>
        The earlier misses informed the rules. We froze the checks before
        collecting the fresh replies. These results cover synthetic receipts and
        one local model. No model can approve a release.
      </p>
      <a href={"/decision" + query + "#counsel"}>
        Audit four new rules step by step →
      </a>
    </section>
  );
}
