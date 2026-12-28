import { useState } from "react";
import { ArrowDown, TriangleAlert } from "lucide-react";
import measured from "../../evaluation/v14/calibration.json";
import captures from "../../evaluation/v14/local-replies.json";
import inputs from "../../evaluation/v14.3/prompts.json";
import results from "../../evaluation/v14.3/report.json";
import { dollars } from "./evidence14";

const methods = [
  ["qwen", "Qwen"],
  ["agreement", "Green test"],
  ["control", "Rule check"],
] as const;
const cells = [
  ["correctPass", "PASS", "PASS", "Correct pass"],
  ["falseHold", "PASS", "HOLD", "False hold"],
  ["falsePass", "HOLD", "PASS", "False pass"],
  ["correctHold", "HOLD", "HOLD", "Correct hold"],
] as const;
type Method = (typeof methods)[number][0];
type Cell = (typeof cells)[number][0];
type Mode = "blind" | "earlier";
type Filter = Cell | "high" | "invalid";

const descriptions = {
  qwen: "Qwen saw the rule, inputs and two charges. It returned a decision and confidence.",
  agreement:
    "The green test passes when the application and test agree. A shared mistake slips through.",
  control:
    "A second program calculates the charge from the rule. This control has the specification in code and helped build the examples.",
};
const labels = {
  high: "High-confidence errors",
  invalid: "Invalid replies",
  falsePass: "Unsafe approvals",
  falseHold: "Unnecessary holds",
  correctPass: "Correct approvals",
  correctHold: "Correct holds",
};

function cardFor(id: string) {
  const fresh = inputs.find((c) => c.id === id);
  if (fresh) return fresh;
  return {
    ...measured.rows.find((r) => r.id === id)!,
    prompt: captures.records.find((r) => r.id === id && r.form === "direct")!
      .prompt,
  };
}

function Receipt({ row }: { row: (typeof results.historical.rows)[number] }) {
  const card = cardFor(row.id);
  const repeated = measured.rows.find((c) => c.id === row.id);
  const sameWrong =
    repeated &&
    Object.values(repeated.replies).every((r) => r?.action === row.qwen) &&
    row.answer !== row.qwen;
  const confidentError =
    row.qwen !== row.answer &&
    row.confidence !== null &&
    row.confidence >= results.summary.highConfidence.minimum;
  const mismatch = [card.program !== row.expected, card.test !== row.expected];
  return (
    <>
      <div className="blind144-numbers">
        {(["Application", "Test", "Rule"] as const).map((label, i) => (
          <div key={label} data-fault={mismatch[i] ?? false}>
            {label}
            <b>{dollars([card.program, card.test, row.expected][i])}</b>
          </div>
        ))}
      </div>
      <p>{card.rule}</p>
      <ul>
        {row.steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ul>
      <div className={confidentError ? "rv-care" : "rv-note"}>
        <b>
          {confidentError ? "Confidently wrong · " : ""}Qwen {row.qwen}
          {row.confidence !== null ? " at " + row.confidence + "%" : ""}
        </b>
        <p>
          Required {row.answer} · Green test {row.agreement} · Rule check{" "}
          {row.control}
        </p>
        {sameWrong && (
          <p>Qwen gave the same wrong answer in all three wordings.</p>
        )}
      </div>
      <details>
        <summary>Inspect this prompt and first reply</summary>
        <p>{card.prompt}</p>
        <code>{row.raw}</code>
      </details>
    </>
  );
}

export function BlindStudy() {
  const [mode, choose] = useState<Mode>("blind");
  const [method, predict] = useState<Method>("qwen");
  const [filter, inspect] = useState<Filter>("falsePass");
  const [id, select] = useState("");
  const { summary: s, rows } = mode === "blind" ? results : results.historical;
  const score = s.methods[method];
  const high = s.highConfidence;
  const shared = rows.filter(
    (r) => r.answer === "HOLD" && r.agreement === "PASS",
  );
  const confidentMisses = shared.filter(
    (r) => r.qwen === "PASS" && r.confidence === 100,
  );
  function change(nextMethod: Method, nextFilter: Filter) {
    predict(nextMethod);
    inspect(nextFilter);
    select("");
  }
  const matched = rows.filter((row) => {
    if (filter === "high") return high.errors.includes(row.id);
    if (filter === "invalid") return row[method] === "INVALID";
    return cells.some(
      ([key, expected, actual]) =>
        key === filter && row.answer === expected && row[method] === actual,
    );
  });
  const current = matched.find((r) => r.id === id) ?? matched[0];
  return (
    <>
      <header className="rv-heading">
        <small>Qwen 3.5 27B · Local first replies</small>
        <h2>Which mistakes would ship?</h2>
        <p>
          A false pass releases a defect. A false hold delays a correct change.
          Compare Qwen with two deterministic checks on the same receipts.
        </p>
      </header>
      <section className="rv-sheet blind144" aria-label="Release decisions">
        <div className="rv-bar">
          <h3>Decisions against the written rule</h3>
          <label>
            <span className="rv-hidden">Study sample</span>
            <select
              value={mode}
              onChange={(e) => {
                choose(e.target.value as Mode);
                change("qwen", "falsePass");
              }}
            >
              <option value="blind">
                Blind study · {results.summary.size} receipts
              </option>
              <option value="earlier">
                Earlier study · {results.historical.summary.size} receipts
              </option>
            </select>
          </label>
        </div>
        <p>
          {mode === "blind"
            ? "Four synthetic billing rules, one direct prompt per receipt. The answer key was sealed before collection."
            : "Two synthetic billing rules. Only the first direct reply for each receipt counts here. Compare the three wordings below."}{" "}
          {s.mustHold} require a hold and {s.mustPass} should pass.
        </p>
        <div
          className="blind144-methods"
          role="group"
          aria-label="Decision method"
        >
          {methods.map(([key, title]) => {
            const m = s.methods[key];
            return (
              <button
                key={key}
                aria-pressed={method === key}
                onClick={() => change(key, "falsePass")}
              >
                {title}
                <span>
                  <b>{m.correct}</b>/{s.size} correct
                </span>
                <span>
                  {m.falsePass} false passes · {m.falseHold} false holds
                </span>
              </button>
            );
          })}
        </div>
        <p>{descriptions[method]}</p>
        <p className="rv-care">
          When the application and test agreed on a wrong amount, Qwen approved{" "}
          <b>
            {confidentMisses.length} of {shared.length}
          </b>{" "}
          receipts at 100% confidence.
        </p>
        <div className="blind144-grid">
          <div>
            <h3>Confusion matrix</h3>
            <p>
              Choose a count to inspect the receipts. Each row shows what the
              rule required.
            </p>
            <table>
              <caption className="rv-hidden">
                Required action by {methods.find(([key]) => key === method)![1]}{" "}
                recommendation
              </caption>
              <thead>
                <tr>
                  <th scope="col">Rule</th>
                  <th scope="col">Said pass</th>
                  <th scope="col">Said hold</th>
                </tr>
              </thead>
              <tbody>
                {["PASS", "HOLD"].map((expected) => (
                  <tr key={expected}>
                    <th scope="row">{expected === "PASS" ? "Pass" : "Hold"}</th>
                    {cells
                      .filter(([, truth]) => truth === expected)
                      .map(([key, truth, action, label]) => (
                        <td key={key}>
                          <button
                            data-error={truth !== action}
                            aria-pressed={filter === key}
                            onClick={() => change(method, key)}
                          >
                            <b>{score[key]}</b>
                            {label}
                          </button>
                        </td>
                      ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <p>
              <b>
                {score.falsePass}/{s.mustHold}
              </b>{" "}
              unsafe approvals ({score.falsePassRate}%)
              <br />
              <b>
                {score.falseHold}/{s.mustPass}
              </b>{" "}
              unnecessary holds ({score.falseHoldRate}%)
            </p>
            {!!score.invalid && (
              <button
                aria-pressed={filter === "invalid"}
                onClick={() => change(method, "invalid")}
              >
                {score.invalid} invalid replies
              </button>
            )}
            <button
              className="blind144-alert"
              aria-pressed={filter === "high"}
              onClick={() => change("qwen", "high")}
            >
              <TriangleAlert aria-hidden="true" />
              Inspect {high.errors.length} confident errors
              <ArrowDown aria-hidden="true" />
            </button>
            <p>
              Of {high.count} Qwen decisions at {high.minimum}% confidence or
              higher, {high.errors.length} were wrong. An invalid reply earns no
              credit and sits outside the matrix.
            </p>
          </div>
          <div className="blind144-receipts">
            <h3 aria-live="polite" aria-atomic="true">
              {labels[filter]} · {matched.length}
            </h3>
            {current ? (
              <>
                <label>
                  Inspect a receipt
                  <select
                    value={current.id}
                    onChange={(e) => select(e.target.value)}
                  >
                    {matched.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.id} · {cardFor(item.id).family}
                        {item.confidence !== null
                          ? " · " + item.confidence + "%"
                          : ""}
                      </option>
                    ))}
                  </select>
                </label>
                <Receipt key={current.id} row={current} />
              </>
            ) : (
              <p>
                No receipts in this cell. Select another count to see its
                evidence.
              </p>
            )}
          </div>
        </div>
        <details>
          <summary>Study design, limits and evidence</summary>
          <p>
            The rule calculation supplies the expected answer. The deterministic
            rule check uses a different implementation. Agreement with that
            control was required when constructing the cases, so its score
            checks consistency.
          </p>
          <p>
            On this sample Qwen averaged {s.meanConfidence}% confidence. Its
            Brier score was {s.brier}. The 95% Wilson interval for accuracy was{" "}
            {s.methods.qwen.interval.join("–")}%. These selected examples cannot
            establish performance on real releases.
          </p>
          {mode === "blind" && (
            <>
              <p>
                Ollama {results.run.runtime} answered one direct prompt per
                receipt. Only the prompt went to the model. The manifest binds
                the shuffled questions, separate key, settings and confidence
                threshold. A local digest can reveal edits. It cannot
                independently certify collection time.
              </p>
              <b>Manifest SHA-256</b>
              <code>{results.run.manifestSha256}</code>
              <b>First replies SHA-256</b>
              <code>{results.run.repliesSha256}</code>
            </>
          )}
        </details>
      </section>
    </>
  );
}
