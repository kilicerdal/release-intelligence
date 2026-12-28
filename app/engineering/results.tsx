import { useState } from "react";
import { ArrowRight, CheckCircle2, Timer } from "lucide-react";
import report from "../../evaluation/engineering/report.json";

const { drills, performance: workloads, protocol } = report;

const counts = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const ms = (us: number) => (us / 1000).toFixed(3) + " ms";

export function Faults() {
  const [selected, change] = useState(0);
  const current = drills[selected];
  return (
    <>
      <div className="eng-row eng-over">
        <div>
          <small>Recorded experiment · Four controls</small>
          <h2>When checkout breaks</h2>
          <p>
            All four trials used a disposable PostgreSQL cluster. Exploring the
            results cannot interrupt a running service.
          </p>
        </div>
      </div>
      <section className="eng-panel">
        <div
          className="eng-choices eng-four"
          role="group"
          aria-label="Recorded fault"
        >
          {drills.map((item, i) => (
            <button
              key={item.title}
              aria-pressed={selected === i}
              onClick={() => change(i)}
            >
              <span>{item.title}</span>
              <b>{item.measure}</b>
            </button>
          ))}
        </div>
        <div className="eng-block">
          <div role="status" aria-atomic="true">
            <small>Trial 0{selected + 1} / 04</small>
            <h3>{current.title}</h3>
            <p>{current.description}</p>
            <div className="eng-track">
              {current.steps.map((s, i) => (
                <div key={s}>
                  <small>0{i + 1}</small>
                  <b>{s}</b>
                </div>
              ))}
            </div>
            <p className="eng-ok eng-tag">
              <CheckCircle2 aria-hidden /> Check passed · {current.measure}
            </p>
          </div>
          <details key={current.title}>
            <summary>Inspect {current.title.toLowerCase()} evidence</summary>
            <pre>{JSON.stringify(current.evidence, null, 2)}</pre>
          </details>
        </div>
      </section>
      <div className="eng-explain">
        <p>
          Restarting PostgreSQL checks rollback of uncommitted work. A completed
          purchase survives a worker exit. These trials do not simulate disk
          loss, a regional outage or a multi-node failover.
        </p>
        <a href="#performance">
          Measure latency <ArrowRight aria-hidden />
        </a>
      </div>
    </>
  );
}

const metrics = ["p50", "p95", "p99"] as const;

export function Performance() {
  const [index, change] = useState(0),
    [slow, injection] = useState(false);
  const row = workloads[index];
  const a = row.baseline,
    b = slow ? row.delayed : row.repeat;
  const delta = slow ? row.delayed_delta : row.repeat_delta;
  const name = slow ? "Injected delay" : "Repeat";
  const maximum = Math.max(a.p99, b.p99);
  const sign = (n: number) => (n > 0 ? "+" : "");
  return (
    <>
      <div className="eng-over">
        <small>Measured transactions · Local PostgreSQL</small>
        <h2>How long does a hold take?</h2>
        <p>
          Each run uses {protocol.connections} independent database connections
          and {protocol.attempts} attempts. Compare two normal runs or test the
          detector with {protocol.delay_ms} ms of extra wait per request.
        </p>
      </div>
      <section className="eng-panel">
        <div className="eng-choices" role="group" aria-label="Workload">
          {workloads.map((w, i) => (
            <button
              key={w.name}
              aria-pressed={index === i}
              onClick={() => change(i)}
            >
              {w.name}
            </button>
          ))}
        </div>
        <div className="eng-block">
          <div className="eng-row">
            <div>
              <small>Workload 0{index + 1} / 03</small>
              <h3>{row.description}</h3>
            </div>
            <button
              className="eng-delay"
              aria-pressed={slow}
              onClick={() => injection(!slow)}
            >
              <Timer aria-hidden /> Compare +{protocol.delay_ms} ms delay
            </button>
          </div>
          <div className="eng-note" role="status" aria-atomic="true">
            <b className={delta.regression ? "eng-warn" : "eng-ok"}>
              {delta.regression ? "Slowdown detected" : "Within threshold"}
            </b>
            <span>{name} vs baseline</span>
            <span>
              p95 {sign(delta.p95_delta_us)}
              {ms(delta.p95_delta_us)}
            </span>
            <span>
              Throughput {sign(delta.throughput_delta_pct)}
              {delta.throughput_delta_pct}%
            </span>
          </div>
          <div className="eng-grid">
            <div>
              <h3>Latency percentiles</h3>
              <p>
                Lower is faster. Bars share a scale from zero to {ms(maximum)}.
              </p>
              {metrics.map((metric) => (
                <div key={metric} className="eng-plot">
                  <b>{metric}</b>
                  {[a, b].map((run, i) => (
                    <div key={i}>
                      <span>{i ? name : "Baseline"}</span>
                      <i aria-hidden>
                        <em
                          style={{ width: (100 * run[metric]) / maximum + "%" }}
                        />
                      </i>
                      <strong>{ms(run[metric])}</strong>
                    </div>
                  ))}
                </div>
              ))}
            </div>
            <div className="eng-focus">
              <small>{name} · Attempts per second</small>
              <strong className="eng-rate">{counts.format(b.rate)}</strong>
              <p>Baseline · {counts.format(a.rate)} attempts/s</p>
              <dl>
                <div>
                  <dt>Elapsed time</dt>
                  <dd>{ms(b.elapsed_us)}</dd>
                </div>
                {Object.entries(b.counts).map(([label, number]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{number}</dd>
                  </div>
                ))}
              </dl>
              <p>
                Every completed attempt counts, including rejections and
                retries. Connection setup, warm-up and HTTP time are excluded.
              </p>
            </div>
          </div>
          <details>
            <summary>How the detector works</summary>
            <p>
              A slowdown requires a throughput drop of at least{" "}
              {protocol.slowdown_pct}% and a p95 increase of at least{" "}
              {Math.round(100 * (protocol.p95_ratio - 1))}% and{" "}
              {protocol.latency_delta_us / 1000} ms. The intentional wait is a
              positive control. It tests whether the detector notices a
              slowdown.
            </p>
            <p>
              Percentiles use the nearest rank. With {protocol.attempts}{" "}
              attempts, p99 is the second slowest observation. The download
              includes every measured duration in microseconds.
            </p>
          </details>
        </div>
      </section>
      <div className="eng-explain">
        <p>
          These short, local samples are sensitive to machine load and
          scheduling. They measure the reservation transaction only and cannot
          establish production capacity.
        </p>
        <a href="#theatre">
          Review reservations <ArrowRight aria-hidden />
        </a>
      </div>
    </>
  );
}
