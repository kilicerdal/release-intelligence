import { useState } from "react";
import { Check, CircleHelp } from "lucide-react";
import data from "../../evaluation/benchmarks/report.json";

const { scale, protocol } = data;
const metrics = { rate: "Reads/s", p50: "p50", p95: "p95", p99: "p99" };
type Metric = keyof typeof metrics;
const metricsList = Object.keys(metrics) as Metric[];
const count = (n: number) => n.toLocaleString("en-US");
const ms = (us: number) => (us / 1000).toFixed(3) + " ms";
const display = (n: number, type: Metric) =>
  type === "rate" ? n.toFixed(2) : ms(n);
const trials = protocol.reads_per_pass * protocol.passes;
export function Scale() {
  const [cards, choose] = useState(protocol.cards[2]);
  const [readers, set] = useState(protocol.readers[2]);
  const [metric, view] = useState<Metric>("rate");
  const points = scale.cases.filter((row) => row.cards === cards);
  const single = points[0];
  const selected = points.find((row) => row.readers === readers)!;
  const maximum = Math.max(...points.map((row) => row[metric]));
  const delta = (selected.p95 - single.p95) / 1000;
  return (
    <div className="bm-scale">
      <div className="bm-intro">
        <div>
          <small>
            PostgreSQL {Math.floor(scale.postgres / 10000)}.
            {scale.postgres % 10000} · Review queue
          </small>
          <h2>How does the queue scale?</h2>
          <p>
            Compare the same mix of review pages at three history sizes. Each
            reader runs on its own database connection. Higher throughput can
            come with slower individual reads.
          </p>
        </div>
        <div className="bm-ledger">
          <div className="bm-count">
            <span>{count(trials * scale.cases.length)}</span>
            <b>Reads checked</b>
          </div>
          <p>
            All pages matched their expected scope, ordering, latest attempt and
            decision history.
          </p>
        </div>
      </div>
      <section className="bm-chart">
        <div className="bm-row">
          <div>
            <h3>Review history</h3>
            <p>{count(cards / 2)} reviews · Two attempts each</p>
          </div>
          <div className="bm-toggles" role="group" aria-label="Stored attempts">
            {protocol.cards.map((n) => (
              <button
                key={n}
                aria-pressed={cards === n}
                onClick={() => choose(n)}
              >
                {count(n)} attempts
              </button>
            ))}
          </div>
        </div>
        <div className="bm-split">
          <div>
            <div className="bm-row">
              <h3>Concurrent readers</h3>
              <div className="bm-toggles" role="group" aria-label="Measure">
                {metricsList.map((key) => (
                  <button
                    key={key}
                    aria-pressed={metric === key}
                    onClick={() => view(key)}
                  >
                    {metrics[key]}
                  </button>
                ))}
              </div>
            </div>
            <p>
              {metric === "rate"
                ? "Higher is faster. The rate counts completed queue pages."
                : "Lower is faster. " +
                  metric.slice(1) +
                  "% of responses finished within the displayed time."}
            </p>
            <div className="bm-bars" role="group" aria-label="Read concurrency">
              {points.map((row) => (
                <button
                  key={row.readers}
                  aria-pressed={row.readers === readers}
                  onClick={() => set(row.readers)}
                >
                  <span>
                    {row.readers} {row.readers === 1 ? "reader" : "readers"}
                  </span>
                  <span className="bm-rail">
                    <i style={{ width: (100 * row[metric]) / maximum + "%" }} />
                  </span>
                  <b>{display(row[metric], metric)}</b>
                </button>
              ))}
            </div>
            <p>
              Each bar starts at zero. The longest is the maximum for this
              history. Select a bar to inspect its two passes.
            </p>
          </div>
          <div className="bm-detail" role="status" aria-atomic="true">
            <small>
              {count(cards)} attempts · {readers}{" "}
              {readers === 1 ? "reader" : "readers"}
            </small>
            <b className="bm-rate">
              {display(selected.rate, "rate")} <span>reads/s</span>
            </b>
            <p>
              {readers === 1
                ? "This is the reference run for this history."
                : (selected.rate / single.rate).toFixed(2) +
                  "× the single-reader rate. p95 changed by " +
                  (delta >= 0 ? "+" : "") +
                  delta.toFixed(3) +
                  " ms."}
            </p>
            <dl>
              {metricsList.slice(1).map((m) => (
                <div key={m}>
                  <dt>{metrics[m]} latency</dt>
                  <dd>{ms(selected[m])}</dd>
                </div>
              ))}
              {selected.passes.map((pass, index) => (
                <div key={index}>
                  <dt>
                    Pass {index + 1} · {protocol.reads_per_pass} reads
                  </dt>
                  <dd>{ms(pass.wall_us)}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
        <details>
          <summary>How the measurements work</summary>
          <div className="bm-method">
            <p>
              <b>Load.</b> Each point contains {trials} reads. Workers start at
              a barrier after one untimed warm-up. They rotate through the first
              two pages, the critical filter and pending Northstar reviews. Each
              page contains up to {protocol.size} cards.
            </p>
            <p>
              <b>Timing.</b> The clock covers the Python queue call, SQL
              execution and result conversion. It excludes connection setup,
              warm-up and HTTP. Rates use total completions divided by combined
              wall time. Percentiles use nearest rank over both passes.
            </p>
            <p>
              <b>Reproduce.</b> Use the CLI from the repository root with
              PostgreSQL tools installed. Each run creates and removes its own
              cluster. Choose a new output path for each run.
            </p>
            <code>
              .venv/bin/python -m assurance.benchmarks run --out
              .local/queue-run.json
            </code>
            <p>
              <b>Raw observations.</b> Download JSON for every worker latency in
              microseconds, the query mix, source hashes and the mutation
              matrix.
            </p>
          </div>
        </details>
      </section>
      <div className="bm-method-note">
        <div>
          <Check aria-hidden /> {count(trials)} verified reads per point
        </div>
        <p>
          <CircleHelp aria-hidden /> These short trials use a local database and
          synthetic reviews. They cannot establish production capacity.
        </p>
      </div>
    </div>
  );
}
