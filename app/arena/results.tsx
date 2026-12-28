import { useState } from "react";
import { ArrowRight, Download } from "lucide-react";
import { Report, nameOf, url } from "./record";

function Protocol({ data }: { data: Report }) {
  const p = data.protocol;
  return (
    <details className="arena-card">
      <summary>How the 4.2-A batch was registered</summary>
      <p>
        We fixed the generator, prompt, scoring and implementation before
        drawing the 12 cases. Both local models saw the same numbered changes
        and tests. Their responses were sealed before we ran the assertions.
      </p>
      <dl className="arena-record">
        {Object.entries({
          Registered: p.registered,
          "Cases drawn": p.drawn,
          "Answers sealed": p.sealed,
          "Scoring started": p.scored,
        }).map(([event, stamp]) => (
          <div key={event}>
            <dt>{event}</dt>
            <dd>
              <time dateTime={stamp}>
                {stamp.slice(0, 19).replace("T", " ")} UTC
              </time>
            </dd>
          </div>
        ))}
        {Object.entries({ "Protocol SHA-256": p.fingerprint, ...p.models }).map(
          ([label, hash]) => (
            <div key={label}>
              <dt>{nameOf(label)}</dt>
              <dd>
                <code>{hash}</code>
              </dd>
            </div>
          ),
        )}
      </dl>
      <p>
        The team authored the risk families and held the records locally. The
        draw was new at collection time. These public cases now serve as replay
        examples. There was no independent custodian.
      </p>
      <a href="/api/arena" download="arena-evidence.json">
        <Download aria-hidden /> Download comparisons and measurements
      </a>
    </details>
  );
}

export function Budget({ data }: { data: Report }) {
  const { full, risk } = data.timing;
  const rows = data.batches["4.2-A"];
  const faults = rows.filter((r) => Object.keys(r.failures).length > 0);
  const saved = (100 * (1 - risk.trials / full.trials)).toFixed(1);
  const reduced = (100 * (1 - risk.median_ms / full.median_ms)).toFixed(1);
  return (
    <div className="arena-budget">
      <div className="arena-card">
        <div className="arena-kicker">
          4.2-A · {rows.length} changes · {faults.length} seeded faults
        </div>
        <h2>{saved}% fewer executions</h2>
        <p>
          The top two tests caught {risk.detected} of {faults.length} faulty
          changes. Median batch time fell by {reduced}% in this local run.
        </p>
        <div className="arena-chart">
          {(
            [
              ["All seven tests", full],
              ["Risk-ranked pair", risk],
            ] as const
          ).map(([label, entry]) => (
            <div key={label}>
              <div className="arena-line">
                <h3>{label}</h3>
                <b>{entry.median_ms.toFixed(3)} ms</b>
              </div>
              <div className="arena-meter" aria-hidden>
                <span
                  style={{
                    width:
                      (100 * entry.median_ms) /
                        Math.max(risk.median_ms, full.median_ms) +
                      "%",
                  }}
                />
              </div>
              <p>
                {entry.trials} executions · {entry.detected}/{faults.length}{" "}
                faults found · {faults.length - entry.detected} missed
              </p>
            </div>
          ))}
        </div>
        <p>
          Five paired passes alternated order. Timing includes ranking for the
          reduced suite, fresh accounts and in-process HTTP requests. Client
          setup and AI inference are excluded.
        </p>
      </div>
      <div className="arena-note">
        <p>
          Small synthetic sample. The selected pair can miss other failures on
          the same change. Keep the full regression gate.
        </p>
        <a href={url("4.2-A", 12)}>
          Inspect case 12 <ArrowRight aria-hidden />
        </a>
      </div>
      <details className="arena-card">
        <summary>Timing samples and selection method</summary>
        <p>
          Both suites use the same seven candidate tests. The selector ranks
          changed terms, critical requirements and previous coverage. Test costs
          are equal. No failure labels or model replies enter this ranking.
        </p>
        <dl className="arena-record">
          {full.samples_ms.map((time, i) => (
            <div key={i}>
              <dt>Pass {i + 1}</dt>
              <dd>
                Full {time.toFixed(3)} ms · Pair {risk.samples_ms[i].toFixed(3)}{" "}
                ms
              </dd>
            </div>
          ))}
        </dl>
      </details>
      <div className="arena-card">
        <h3>Which tests survived the cut?</h3>
        <p>
          Follow a case to compare individual picks. A single failing test is
          enough to detect a faulty change.
        </p>
        <dl className="arena-evidence">
          {rows.map((row) => {
            const failures = Object.keys(row.failures);
            const hits = failures.filter((k) => row.risk?.includes(k));
            return (
              <div key={row.id}>
                <dt>
                  <a href={url("4.2-A", row.id)}>
                    Case {row.id}
                    <ArrowRight aria-hidden />
                  </a>
                </dt>
                <dd>
                  <code>{row.risk?.join(" + ")}</code>
                </dd>
                <dd>
                  {failures.length
                    ? hits.length +
                      " of " +
                      failures.length +
                      " failing tests retained"
                    : "Control · no failure"}
                </dd>
              </div>
            );
          })}
        </dl>
      </div>
      <Protocol data={data} />
    </div>
  );
}

export function Reliability({ data }: { data: Report }) {
  const methods = [...new Set(data.history.map((h) => h.method))];
  const [method, setMethod] = useState("all");
  const selected = data.history.filter(
    (h) => method === "all" || method === h.method,
  );
  return (
    <div className="arena-history">
      <div className="arena-card">
        <div className="arena-kicker">First pick · Three recorded studies</div>
        <div className="arena-line">
          <h2>How often did a pick find the fault?</h2>
          <label>
            Method
            <select value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="all">All methods</option>
              {methods.map((m) => (
                <option key={m} value={m}>
                  {nameOf(m)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p>
          Each bar shows credited discoveries per faulty change, including cases
          where no failing test was offered. Counts below each bar cover every
          case, including controls.
        </p>
        <div aria-live="polite">
          {["v2", "v4", "4.2-A"].map((version) => {
            const group = selected.filter((h) => h.version === version);
            return (
              <div className="arena-group" key={version}>
                <h3>{version}</h3>
                {group.length === 0 ? (
                  <p>This model was absent from the study.</p>
                ) : (
                  group.map((s) => (
                    <div key={s.method} className="arena-history-row">
                      <b>{nameOf(s.method)}</b>
                      <div>
                        <div className="arena-line">
                          <div className="arena-meter" aria-hidden>
                            <span
                              style={{
                                width: (s.credited * 100) / s.faults + "%",
                              }}
                            />
                          </div>
                          <b>
                            {s.credited}/{s.faults} found · {s.missed} missed
                          </b>
                        </div>
                        <p>
                          {s.accepted}/{s.trials} accepted · {s.abstained}{" "}
                          abstained
                          {s.method !== "rules" && (
                            <>
                              {" "}
                              · {s.weak} weak citations · {s.unsupported}{" "}
                              unavailable test{s.unsupported === 1 ? "" : "s"}
                              {s.requests != null && (
                                <> · {s.requests} requests</>
                              )}
                            </>
                          )}
                        </p>
                      </div>
                    </div>
                  ))
                )}
              </div>
            );
          })}
        </div>
      </div>
      <div className="arena-note">
        <p>
          The v2 and v4 studies share cases. The 4.2-A batch draws new
          combinations from known risks. Different inputs and rules prevent a
          direct trend estimate.
        </p>
        <a href={url("4.2-A", 1)}>
          Open new batch <ArrowRight aria-hidden />
        </a>
      </div>
      <details className="arena-card">
        <summary>How to read these counts</summary>
        <p>
          Acceptance checks eligibility. A discovery also requires an observed
          assertion failure. A weak citation points outside the change or lacks
          a matching term. An unavailable test exists in the catalog but was
          absent from the offered list.
        </p>
        <p>
          Rules may pick by priority without citing a line. The v2 baseline uses
          the archived ranked choice. We split v2 rejections by checking
          recorded responses again and preserve the original credit. Its request
          counts are omitted.
        </p>
        <p>
          Requests include unsuccessful format attempts. The 27B model needed
          one format retry in both v4 and 4.2-A. The manual comparison never
          affects these counts.
        </p>
        <a href="/lab#study">
          Review the original v4 study and fixture corrections{" "}
          <ArrowRight aria-hidden />
        </a>
      </details>
      <Protocol data={data} />
    </div>
  );
}
