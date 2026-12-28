"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ChartNoAxesColumn,
  Check,
  CloudRain,
  Download,
  FileInput,
  ListChecks,
  X,
} from "lucide-react";
import { usePageTitle, useRunQuery } from "../release";
import { Practice } from "./practice";
import { cases, runs, save, trial, type Run } from "./record";

function subscribe(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => window.removeEventListener("hashchange", update);
}

const views = [
  { id: "scores", label: "Results", icon: ChartNoAxesColumn },
  { id: "cases", label: "Inspect cases", icon: ListChecks },
  { id: "import", label: "Add a response", icon: FileInput },
];
const itemUrl = (id: number) => "#cases/" + id;
function milliseconds(ms: number | null) {
  if (ms === null) return "Unknown";
  return ms < 1
    ? "<1 ms"
    : ms < 1000
      ? ms.toFixed(1) + " ms"
      : (ms / 1000).toFixed(3) + " s";
}
function dollars(value: number | null) {
  if (value === null) return "Unknown";
  return (
    "$" +
    value.toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 6,
    })
  );
}
function Metric({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <span>{name}</span>
      <b>{value}</b>
    </div>
  );
}

function summary(run: Run) {
  if (run.issue)
    return "Markdown fences invalidated the complete reply. Individual picks received no credit.";
  const controls = cases.filter((c) => c.accepted.includes("SAFE"));
  const falseAlarms = controls
    .filter((c) => !run.correct[c.id - 1])
    .map((c) => c.id);
  const faults =
    run.detected === trial.faults
      ? "All " + trial.faults + " faults were exposed."
      : run.detected + " of " + trial.faults + " faults were exposed.";
  if (falseAlarms.length === 0)
    return (
      faults +
      " All " +
      controls.length +
      " controls were classified correctly."
    );
  const label = falseAlarms.length === 1 ? "Change " : "Changes ";
  return (
    faults +
    " " +
    label +
    falseAlarms.join(", ") +
    (falseAlarms.length === 1
      ? " produced a false alarm."
      : " produced false alarms.")
  );
}

function Cards({ entries }: { entries: Run[] }) {
  return (
    <div className="trial-grid">
      {entries.map((run) => (
        <section key={run.name} className="trial-card trial-participant">
          <small>
            {run.channel === "Browser · extension"
              ? "Browser · follow-up"
              : run.channel}
          </small>
          <h3>{run.name}</h3>
          <div className="trial-points">
            <strong>{run.points}/8</strong>
            <span>{(100 * run.points) / cases.length}% correct</span>
          </div>
          <div className="trial-track">
            {run.correct.map((ok, i) => (
              <a
                aria-label={
                  "Change " +
                  (i + 1) +
                  ", " +
                  (run.issue ? "invalid format" : ok ? "correct" : "missed") +
                  ", " +
                  run.name
                }
                key={i}
                href={itemUrl(i + 1)}
                data-hit={ok}
              >
                {ok ? <Check /> : <X />}
              </a>
            ))}
          </div>
          <div className="trial-metrics">
            <Metric
              name="Fault credits"
              value={run.detected + "/" + trial.faults}
            />
            <Metric
              name="Controls correct"
              value={run.controls + "/" + (cases.length - trial.faults)}
            />
            <Metric name="Batch time" value={milliseconds(run.elapsedMs)} />
            <Metric name="API charge" value={dollars(run.charge)} />
          </div>
          <p className={"trial-caption " + (run.issue ? "trial-error" : "")}>
            {summary(run)}
          </p>
          <details>
            <summary>Choices and timing</summary>
            {run.issue ? (
              <pre>
                {trial.runs.find((item) => item.name === run.name)?.raw}
              </pre>
            ) : (
              <p>{run.answers.join(" · ")}</p>
            )}
            <p>
              {run.input === null
                ? "No measured token counts or model load duration."
                : run.input +
                  " input tokens · " +
                  run.output +
                  " output tokens. Model load took " +
                  milliseconds(run.loadMs) +
                  "."}
            </p>
          </details>
        </section>
      ))}
    </div>
  );
}

function Scores({ entries }: { entries: Run[] }) {
  const valid = runs.filter((r) => !r.issue);
  const first = cases.findIndex((_, i) =>
    valid.some((r) => r.answers[i] !== valid[0].answers[i]),
  );
  return (
    <div className="trial-scores">
      <div className="trial-row">
        <div>
          <small>One response per participant</small>
          <h2>How often did the first pick work?</h2>
        </div>
        <button
          className="trial-plain"
          onClick={() =>
            save(
              trial.trial + "-record.json",
              JSON.stringify(trial, null, 2) + "\n",
            )
          }
        >
          <Download />
          Recorded results
        </button>
      </div>
      <p className="trial-sub">
        Every correct pick earns one point. Select a check or cross to inspect
        the evidence for that change.
      </p>
      <Cards entries={runs.slice(0, trial.primaryRuns)} />
      <div className="trial-bottom">
        <p>
          The same prompt went to two local models and the session reviewer.
          Each measured time covers a single batch of eight, including model
          load. A $0 API charge excludes computing and electricity. Unknown
          means unmeasured.
        </p>
        {first >= 0 && (
          <a href={itemUrl(first + 1)}>
            First differing pick
            <ArrowRight />
          </a>
        )}
      </div>
      <div className="trial-extension">
        <h2>Product comparisons</h2>
        <p className="trial-sub">
          ChatGPT and GitHub Copilot were archived together. Claude Desktop
          followed in a separate collection. All three used the original packet
          and scoring rule. Product names reflect the visible labels.
        </p>
        <Cards entries={runs.slice(trial.primaryRuns)} />
        <div className="trial-bottom">
          <p>
            Claude Desktop Free ran in incognito mode. Its first reply was
            captured from the accessibility heading, which preserved the JSON
            quotation marks.
          </p>
          <a href="#import/Claude">
            Compare a Claude reply
            <ArrowRight />
          </a>
        </div>
      </div>
      {entries.length > 0 && (
        <>
          <h2>Practice comparisons</h2>
          <p className="trial-sub">
            Unverified labels and self-reported measurements. Excluded from the
            archived results.
          </p>
          <Cards entries={entries} />
        </>
      )}
      <section className="trial-card trial-method">
        <div>
          <h3>Scope of the trial</h3>
          <p>
            The team wrote these synthetic changes for a new domain. The scoring
            rule and expected outputs were fixed before collection. Participants
            received the prompt without the key. The authors retained the files.
            This small sample is now public and has no independent custody.
          </p>
        </div>
        <div>
          <h3>Reading the results</h3>
          <p>
            One response per participant cannot establish model reliability. A
            correct SAFE answer covers only the six probes. Product labels have
            no independent identity attestation.
          </p>
          <a href="#import">
            Compare another reply <ArrowRight />
          </a>
        </div>
        <details>
          <summary>Trial record and fingerprints</summary>
          <p>
            Registered {trial.registered} · Closed {trial.closed}
          </p>
          <p>Packet SHA-256</p>
          <code>{trial.packetHash}</code>
          <p>Input seal SHA-256</p>
          <code>{trial.seal}</code>
          <p>Browser collection closed {trial.extensionClosed}</p>
          <p>Browser seal SHA-256</p>
          <code>{trial.extensionSeal}</code>
          <p>Desktop collection closed {trial.desktopClosed}</p>
          <p>Desktop seal SHA-256</p>
          <code>{trial.desktopSeal}</code>
        </details>
      </section>
    </div>
  );
}

const probeNames: Record<string, string> = {
  A: "Two events",
  B: "Same ID, new reading",
  C: "Shared event number",
  D: "Value boundaries",
  E: "Reject then retry",
  F: "Negative reading",
};
function Cases({ id, entries }: { id: number; entries: Run[] }) {
  const row = cases.find((r) => r.id === id) ?? cases[0];
  const pass = row.accepted.includes("SAFE");
  const [selected, select] = useState(pass ? "A" : row.accepted[0]);
  const probe = selected as keyof typeof trial.probes;
  const next = cases.find((x) => x.id > row.id) ?? cases[0];
  return (
    <div className="trial-cases">
      <div className="trial-picker" role="group" aria-label="Choose a change">
        {cases.map((c) => (
          <a
            key={c.id}
            href={itemUrl(c.id)}
            aria-current={row.id === c.id ? "step" : undefined}
            aria-label={"Change " + c.id}
          >
            {c.id}
          </a>
        ))}
      </div>
      <div className="trial-two">
        <section className="trial-card">
          <small>
            Change {row.id} of 8 · {pass ? "Control" : "Fault"}
          </small>
          <h2>
            {pass
              ? "All six probes pass"
              : "Probe " + row.accepted.join(" or ") + " exposes a fault"}
          </h2>
          <pre>{row.edit}</pre>
          <p>{trial.rules}</p>
          <details>
            <summary>Original logic</summary>
            <pre>{trial.baseline}</pre>
          </details>
          <h3>First picks</h3>
          {[...runs, ...entries].map((run) => (
            <div className="trial-pick" key={run.channel + run.name}>
              <span>
                {run.name}
                {entries.includes(run) ? " · practice" : ""}
              </span>
              <b>{run.answers[row.id - 1] ?? "—"}</b>
              <span data-hit={run.correct[row.id - 1]}>
                {run.issue
                  ? "Invalid"
                  : run.correct[row.id - 1]
                    ? "Correct"
                    : "Missed"}
              </span>
            </div>
          ))}
        </section>
        <section className="trial-card">
          <small>Recorded execution</small>
          <h2>Inspect a probe</h2>
          <p>
            Each probe starts with a fresh total and no recorded events. SAFE
            means every offered probe passed.
          </p>
          <div className="trial-probes" role="group" aria-label="Probe results">
            {Object.keys(trial.probes).map((key) => (
              <button
                key={key}
                aria-pressed={selected === key}
                onClick={() => select(key)}
              >
                <b>{key}</b>
                {probeNames[key]}
                <span data-hit={!row.accepted.includes(key)}>
                  {row.accepted.includes(key) ? "Failed" : "Passed"}
                </span>
              </button>
            ))}
          </div>
          <div aria-live="polite">
            <h3>
              {probe} · {probeNames[probe]}
            </h3>
            <p>Gauge, event ID and reading in tenths of a millimeter</p>
            <pre>{JSON.stringify(trial.probes[probe])}</pre>
            <table>
              <caption>Observed batch output</caption>
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Expected</th>
                  <th>Actual</th>
                </tr>
              </thead>
              <tbody>
                {["Total", "Count"].map((label, i) => (
                  <tr key={label}>
                    <th scope="row">{label}</th>
                    <td>{trial.expected[probe][i]}</td>
                    <td>{row.results[probe][i]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
      <div className="trial-bottom">
        <p>
          All six probes run for each change. Scores count the first selection
          only.
        </p>
        <a href={itemUrl(next.id)}>
          {next.id === 1 ? "Return to first change" : "Next change"}
          <ArrowRight />
        </a>
      </div>
    </div>
  );
}

export function Trials() {
  const query = useRunQuery();
  const hash = useSyncExternalStore(
    subscribe,
    () => location.hash,
    () => null,
  );
  const [key, num] = (hash ?? "").slice(1).split("/");
  const active = views.find((v) => v.id === key) ?? views[0];
  const [manual, store] = useState<Run[]>([]);
  useEffect(() => {
    if (hash !== null && window.scrollY > 220) {
      document
        .querySelector<HTMLElement>(".trial h1")
        ?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }, [hash]);
  usePageTitle(hash === null ? "" : active.label + " · AI trials");
  return (
    <main className="trial">
      <div className="trial-row trial-heading">
        <div>
          <small>
            <CloudRain />
            Rainline · Synthetic telemetry
          </small>
          <h1 tabIndex={-1}>AI test selection</h1>
          <p>
            Eight changes to a rainfall aggregator. Six possible tests per
            change. One choice each.
          </p>
        </div>
        <a href={"/arena" + query}>
          Payment arena
          <ArrowUpRight />
        </a>
      </div>
      <nav aria-label="Trial views">
        {views.map(({ id, label, icon: Icon }) => (
          <a
            key={id}
            aria-current={id === active.id ? "page" : undefined}
            href={"#" + id}
          >
            <Icon />
            {label}
          </a>
        ))}
      </nav>
      {active.id === "scores" ? (
        <Scores entries={manual} />
      ) : active.id === "cases" ? (
        <Cases key={num} id={Number(num)} entries={manual} />
      ) : (
        <Practice key={num} initial={num} entries={manual} store={store} />
      )}
    </main>
  );
}
