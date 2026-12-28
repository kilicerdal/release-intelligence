import { useState } from "react";
import { ArrowUpRight } from "lucide-react";
import baseline from "../../evaluation/independent/report.json";
import report from "../../evaluation/independent/current/report.json";
import protocol from "../../evaluation/independent/protocol.json";
import inputs from "../../evaluation/independent/inputs.json";
import original from "../../evaluation/independent/predictions.json";
import current from "../../evaluation/independent/current/predictions.json";
import labels from "../../evaluation/independent/labels.json";
import styles from "./independent.module.css";

const group = inputs.maxLength[0];
const limit = group.schema.maxLength;
const examples = ([1, 3] as const).map((position) => {
  const id = `maxLength/1/${position}` as const;
  return {
    id,
    value: String(group.values[position - 1]),
    valid: labels[id],
    before: original[id],
    after: current[id],
  };
});
const compatible = report.cases - report.defects;
const source = `${protocol.source}/blob/${protocol.revision}/${protocol.directory}/maxLength.json`;

export function Independent() {
  const [selected, select] = useState(examples[0]);
  const { value, valid, before, after } = selected;
  return (
    <section
      className={`sig-pad ${styles.study}`}
      aria-labelledby="independent-title"
    >
      <div>
        <small>OpenAPI 3.1 · {report.cases} regression cases</small>
        <h2 id="independent-title">
          {report.primary.tp} breaks caught, {report.primary.fp} false alarms
        </h2>
        <table aria-label="Strict check results">
          <thead>
            <tr>
              <th scope="col">Strict check</th>
              <th scope="col">Original</th>
              <th scope="col">Current</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Real breaks flagged</th>
              <td>
                {baseline.primary.tp} / {baseline.defects}
              </td>
              <td>
                {report.primary.tp} / {report.defects}
              </td>
            </tr>
            <tr>
              <th scope="row">False alarms</th>
              <td>
                <span className="sig-badge sig-warning">
                  {baseline.primary.fp} / {compatible}
                </span>
              </td>
              <td>
                <span className="sig-badge sig-ok">
                  {report.primary.fp} / {compatible}
                </span>
              </td>
            </tr>
            <tr>
              <th scope="row">Review only</th>
              <td>{baseline.primary.review_only}</td>
              <td>{report.primary.review_only}</td>
            </tr>
          </tbody>
        </table>
        <p>
          Each old request allowed one value. The checker now tests that value
          against the new schema. We knew the outcomes before making the fix.
        </p>
        <details>
          <summary>How the examples were scored</summary>
          <p>
            The JSON Schema Test Suite supplied the values, schemas and answers.
            Strict mode flags both Breaking and Review. The review-only row
            counts cases already included in the two rows above.
          </p>
          <p>
            A second pass added explicit constraints to the same values. The
            current checker flagged {report.paired.tp} real breaks and cleared{" "}
            {report.paired.tn} compatible changes on that pass. Both passes
            together had {report.primary.errors + report.paired.errors}{" "}
            comparison errors. These examples are separate from the selected
            revisions and cannot predict performance on new contracts.
          </p>
          <a href={source}>
            View upstream examples <ArrowUpRight aria-hidden />
          </a>
        </details>
      </div>
      <div className={styles.inspect}>
        <div
          className={styles.choose}
          role="group"
          aria-label="Inspect example"
        >
          {examples.map((example) => (
            <button
              className="sig-light"
              key={example.id}
              aria-pressed={selected === example}
              onClick={() => select(example)}
            >
              {example.valid ? "False alarm" : "Real break"}
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true">
          <div className={styles.example}>
            <div className={styles.letters} aria-hidden>
              {Array.from({ length: limit + 1 }, (_, i) => (
                <code
                  key={i}
                  className={i >= limit && value[i] ? "sig-bad" : ""}
                >
                  {value[i]}
                </code>
              ))}
            </div>
            <div>
              <code>{selected.id}</code>
              <h3>
                {JSON.stringify(value)} {valid ? "fits" : "exceeds"} the {limit}
                -character limit
              </h3>
            </div>
          </div>
          <p>
            {valid
              ? "The original checker flagged the new limit. The only allowed string already fits, so the current checker clears it."
              : "The new schema rejects the only allowed string. Both checks catch the break, even when the old schema explicitly states the length."}
          </p>
          <table aria-label="Example verdicts">
            <thead>
              <tr>
                <th scope="col">Old schema</th>
                <th scope="col">Original</th>
                <th scope="col">Current</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Value only</th>
                <td>{before.primary}</td>
                <td>{after.primary}</td>
              </tr>
              <tr>
                <th scope="row">Value + length</th>
                <td>{before.paired}</td>
                <td>{after.paired}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
