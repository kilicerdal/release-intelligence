import { useState } from "react";
import {
  ArrowRight,
  Workflow,
  Database,
  ClipboardCheck,
  GitPullRequest,
  FlaskConical,
} from "lucide-react";
import verdicts from "../../evaluation/v7.0/verdicts.json";
import study from "../../evaluation/research/report.json";
import checks from "../../evaluation/v8.0/forensics.json";
import interop from "../../assurance/interop/observation.json";
import replay from "../../evaluation/v8.0/rollout.json";
import { usd, save } from "./model";

const guide = [
  "Check the amounts",
  "Compare releases",
  "Question AI confidence",
  "Protect a customer",
];
export function Guide() {
  const [index, go] = useState(0),
    [id, choose] = useState("substituted"),
    [guess, answer] = useState("");
  const v = verdicts.find((item) => item.id === id)!;
  const calibration = study.local[1].metrics.calibration.bins[2];
  return (
    <section className="ir-panel">
      <div className="ir-tag">Guided evidence tour · {index + 1} / 4</div>
      <h1>{guide[index]}</h1>
      <div className="ir-actions">
        {guide.map((s, i) => (
          <button key={s} aria-pressed={index === i} onClick={() => go(i)}>
            {s}
          </button>
        ))}
      </div>
      {!index && (
        <>
          <label>
            Recorded test run
            <select value={id} onChange={(e) => choose(e.target.value)}>
              {verdicts.map((row) => (
                <option key={row.id} value={row.id}>
                  {row.label}
                </option>
              ))}
            </select>
          </label>
          <div className="ir-note" aria-live="polite">
            <b>
              {v.passed} / {v.checks} passed · {v.status}
            </b>
            <p>{v.note}</p>
          </div>
          <div className="ir-line">
            <b>Required</b>
            <b>Observed</b>
            <b>Evidence</b>
          </div>
          {v.evidence
            .filter((e) => e.name.startsWith("high"))
            .map((e) => (
              <div className="ir-line" key={e.name}>
                <span>{usd(e.expected)}</span>
                <span>{e.actual == null ? "Missing" : usd(e.actual)}</span>
                <span>{e.outcome}</span>
              </div>
            ))}
          <p>{v.action}</p>
        </>
      )}
      {index === 1 && (
        <div className="ir-grid">
          <div className="ir-note">
            <b>Original · nine checks</b>
            <h2>$950.00 left</h2>
            <div
              className="ir-blocks"
              role="img"
              aria-label="Nine passing tests"
            >
              {Array.from({ length: 9 }, (_, i) => (
                <span key={i} />
              ))}
            </div>
            <b>9 passed · retry missing</b>
            <p>
              Retry a $25 debit from $1,000. Every check passes while the
              provider debits twice. A balance assertion reveals the extra
              posting.
            </p>
          </div>
          <div className="ir-note">
            <b>v7 · ten checks</b>
            <h2>Three substitutions</h2>
            <div
              className="ir-blocks"
              role="img"
              aria-label="Seven matching and three substituted tests"
            >
              {Array.from({ length: 10 }, (_, i) => (
                <span key={i} data-mismatch={i >= 7} />
              ))}
            </div>
            <b>10 passed · 7 matched</b>
            <p>
              Checking the receipt alone still lets a $25 retry stand in for
              $500.01. The independent registry compares required and observed
              amounts, even if the name matches.
            </p>
          </div>
        </div>
      )}
      {index === 2 && (
        <>
          <p>
            Qwen 27B reported {((calibration.mean ?? 0) * 100).toFixed(3)}% mean
            confidence on eight synthetic cases. How many first decisions were
            exactly right?
          </p>
          <div className="ir-actions">
            {["4", "7", "8"].map((n) => (
              <button
                key={n}
                aria-pressed={guess === n}
                onClick={() => answer(n)}
              >
                {n} of 8
              </button>
            ))}
          </div>
          {guess && (
            <div className="ir-note" role="status">
              <b>
                {Number(guess) === calibration.hits
                  ? "Correct. "
                  : "Check the evidence. "}
                {calibration.hits} of {calibration.total} were exact.
              </b>
              <p>
                The smaller 3B model returned zero valid first replies.
                Formatting and accuracy are separate outcomes. This small local
                study cannot rank providers.
              </p>
            </div>
          )}
        </>
      )}
      {index === 3 && (
        <>
          <p>
            A $25 payment posted twice. The balance fell to $950 for six
            minutes. A $960 purchase was declined before the reversal restored
            $975.
          </p>
          <div className="ir-note">
            <b>The final balance hides the declined purchase.</b>
            <p>
              Assert the balance when the authorization occurs. In the refund
              case, inspect both writes and check their sum before clearing the
              release.
            </p>
          </div>
        </>
      )}
      {index < 3 ? (
        <button onClick={() => go(index + 1)} className="ir-primary">
          Next finding <ArrowRight size={16} />
        </button>
      ) : (
        <a className="ir-primary" href="#incident">
          Make a release decision →
        </a>
      )}
    </section>
  );
}
const systems = [
  [
    GitPullRequest,
    "Change",
    "Bind the comparison",
    "The CLI resolves commits, reads changed paths and checks the supplied report revision. Mapped JUnit outcomes alone cannot establish what actually ran.",
    "./ri analyze --packet evaluation/v8.0/referencing.json",
  ],
  [
    FlaskConical,
    "Execution",
    "Reproduce the overlap",
    "Two synchronized workers take the same snapshot. A controlled write order makes the fault repeatable and a valid $60 plus $40 split protects the repair.",
    "./ri reproduce FAILURE-104",
  ],
  [
    Database,
    "State",
    "Check customer records",
    "Compare reference and candidate responses, then reconcile by order. A code rollback leaves the previous excess credits intact.",
    "./ri investigate PAYMENT-482",
  ],
  [
    Workflow,
    "Policy",
    "Follow all affected services",
    "Follow checkout through payments and receipts to the ledger. A missing node or dependency cycle prevents an unqualified clearance.",
    "./ri explain --decision BLOCK",
  ],
  [
    ClipboardCheck,
    "Review",
    "Retain a regression",
    "The reviewer owns the decision. Preserve a runnable counterexample and test the same input against the repaired version.",
    "./ri verify --repair PAYMENT-482",
  ],
] as const;
export function Architecture() {
  const [i, select] = useState(1),
    [cycle, toggle] = useState(false);
  const [, label, title, text, command] = systems[i];
  return (
    <section className="ir-panel">
      <div className="ir-tag">Architecture · select a component</div>
      <h1>How a change becomes evidence.</h1>
      <div className="ir-graph">
        {systems.map(([Icon, name], j) => (
          <button key={name} onClick={() => select(j)} aria-pressed={j === i}>
            <Icon size={25} />
            {name}
          </button>
        ))}
      </div>
      <div className="ir-note" aria-live="polite">
        <div className="ir-tag">{label}</div>
        <h2>{title}</h2>
        <p>{text}</p>
        <code>{command}</code>
      </div>
      <h2>Dependency paths</h2>
      <p>
        Two routes lead back to a shared ledger. Inspect the paths with a
        blocked ledger or a circular dependency.
      </p>
      <button aria-pressed={cycle} onClick={() => toggle(!cycle)}>
        {cycle ? "Show blocked ledger" : "Introduce a cycle"}
      </button>
      {(cycle ? replay.cycle : replay.dependencies).map((row, k) => (
        <div className="ir-line" key={k}>
          <span>{row.path.join(" → ")}</span>
          <b className="ir-bad">{row.issue}</b>
        </div>
      ))}
    </section>
  );
}
export function Evidence({ offline }: { offline: boolean }) {
  const [status, set] = useState("");
  async function run() {
    set("Measuring…");
    try {
      const response = await fetch("/api/incident/shadow", { method: "POST" });
      if (!response.ok) throw Error();
      const value = await response.json();
      set(
        "Full minus selected median · " +
          (value.median_difference_ns / 1e6).toFixed(2) +
          " ms over three rounds. Missed checks · " +
          value.missed.join(", "),
      );
    } catch {
      set("Measurement unavailable. Retry or run ./ri shadow locally.");
    }
  }
  return (
    <section className="ir-panel">
      <h2>Engineering portfolio</h2>
      <p>
        Recorded controls from synthetic experiments. Expand an observation to
        see the expected behavior.
      </p>
      <div className="ir-actions">
        <button
          onClick={() =>
            save(
              "engineering-evidence.json",
              JSON.stringify({ checks, interop, replay }, null, 2),
            )
          }
        >
          Download 24 checks and replay
        </button>
        {!offline && (
          <>
            <a href="/api/incident/replay.zip">
              Download standalone reproduction
            </a>
            <button disabled={status === "Measuring…"} onClick={run}>
              Measure test selection
            </button>
          </>
        )}
      </div>
      <p role="status">{status}</p>
      {Object.entries(checks).map(([name, rows], i) => (
        <div key={name}>
          <h3>
            {["Test quality", "Failure reproduction", "Payment integrity"][i]}
          </h3>
          {rows.map((row) => (
            <details key={row.id}>
              <summary>{row.title}</summary>
              <p>{row.finding}</p>
              <p>
                <b>
                  {row.detected && row.repaired
                    ? "Verified control"
                    : "Review needed"}
                </b>{" "}
                · {row.control}
              </p>
            </details>
          ))}
        </div>
      ))}
      <h3>Cross-language checks</h3>
      {interop.checks.map((row) => (
        <details key={row.id}>
          <summary>{row.title}</summary>
          <p>{row.observation}</p>
          <p>{row.control}</p>
        </details>
      ))}
    </section>
  );
}
