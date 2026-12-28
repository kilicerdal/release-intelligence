"use client";
import { useEffect, useState } from "react";
import {
  ArrowRight,
  Play,
  Download,
  GitBranch,
  Microscope,
  Server,
  FolderGit2,
  BrainCircuit,
  Activity,
  Check,
  ArrowUpRight,
} from "lucide-react";
import benchmark from "../../evaluation/v10/benchmark.json";
import { request, useRunQuery, usd } from "../release";
import { History, Integrity, Resilience } from "./Studies";
import { Project } from "./Project";
import { Models } from "./Models";

const chapters = [
  ["case", "Live case", Activity],
  ["history", "Git history", GitBranch],
  ["tests", "Test quality", Microscope],
  ["systems", "Recovery", Server],
  ["models", "AI review", BrainCircuit],
  ["project", "Your project", FolderGit2],
] as const;

type Result = {
  domain: string;
  case: number;
  input: object;
  expected: unknown;
  candidate: unknown;
  repair: unknown;
  blocked: boolean;
  repaired: boolean;
  fingerprint: string;
};
type Answer = {
  decision: string;
  method: string;
  warning: string;
  digest: string;
  citations: {
    id: string;
    statement: string;
    proof: unknown;
    source: string;
    selector: string;
  }[];
};
function value(domain: string, result: unknown) {
  if (domain === "payments" && Array.isArray(result))
    return result.map(usd).join(" + ") || "No credits";
  if (domain === "library") return result ? "Overdue" : "On time";
  if (domain === "fulfillment") return String(result) + " units";
  if (result === null) return "Released";
  return Array.isArray(result) ? result.join(" · ") : String(result);
}

function Assistant({ domain, index }: { domain: string; index: number }) {
  const [question, set] = useState("Why block this release?"),
    [model, choose] = useState(false),
    [available, enabled] = useState(false);
  const [reply, write] = useState<Answer>(),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  useEffect(() => {
    request<{ model: boolean }>("field/options")
      .then((v) => enabled(v.model))
      .catch(() => enabled(false));
  }, []);
  async function ask() {
    if (!question.trim() || busy) return;
    wait(true);
    warn("");
    write(undefined);
    try {
      write(
        await request<Answer>("field/ask", {
          domain,
          index,
          question: question.trim(),
          model,
        }),
      );
    } catch {
      warn("Could not verify the evidence. Retry with the local API running.");
    } finally {
      wait(false);
    }
  }
  return (
    <section className="ix-panel ix-ask">
      <div className="ix-row">
        <h2>
          <BrainCircuit /> Ask about this case
        </h2>
        <span className="ix-tag">Local only</span>
      </div>
      <p>
        Answers quote replay facts. The model can select citations but cannot
        change the decision.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void ask();
        }}
      >
        <div className="ix-form">
          <input
            type="text"
            maxLength={320}
            minLength={2}
            aria-label="Question about this case"
            required
            disabled={busy}
            value={question}
            onChange={(e) => {
              set(e.target.value);
              write(undefined);
            }}
          />
          <button disabled={busy || question.trim().length < 2}>
            {busy ? "Checking…" : "Ask"}
            <ArrowRight />
          </button>
        </div>
        {available ? (
          <label className="ix-check">
            <input
              type="checkbox"
              disabled={busy}
              checked={model}
              onChange={(e) => {
                choose(e.target.checked);
                write(undefined);
              }}
            />
            Use local Qwen 27B to select evidence
          </label>
        ) : (
          <small>
            Evidence search is active. Enable the local model at launch for AI
            selection.
          </small>
        )}
        <div className="ix-actions">
          {[
            "Which test caught this?",
            "How can we fix it?",
            "How many cases failed?",
          ].map((q) => (
            <button
              key={q}
              className="ix-chip"
              type="button"
              disabled={busy}
              onClick={() => {
                set(q);
                write(undefined);
              }}
            >
              {q}
            </button>
          ))}
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {reply && (
        <div className="ix-answer" aria-live="polite">
          <strong>
            {reply.method} · {reply.decision}
          </strong>
          {reply.warning && <p className="ix-alert">{reply.warning}</p>}
          {!reply.citations.length && (
            <p>
              No supported answer. Ask about this case’s results, test or
              repair.
            </p>
          )}
          {reply.citations.map((c) => (
            <div key={c.id}>
              <p>{c.statement}</p>
              <details>
                <summary>
                  {c.source} · {c.selector}
                </summary>
                <pre tabIndex={0}>{JSON.stringify(c.proof, null, 2)}</pre>
              </details>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function Live() {
  const [d, select] = useState(0),
    [index, pick] = useState(0),
    [result, set] = useState<Result>(),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  const [stage, move] = useState(0),
    [auto, play] = useState(false);
  const current = benchmark.domains[d],
    domain = current.domain;
  const sample = result ?? current.samples[index];
  const steps = ["Inputs", "Candidate", "Assertion", "Repair"];
  useEffect(() => {
    if (!auto || !result) return;
    if (stage >= 3) {
      play(false);
      return;
    }
    const timer = setTimeout(() => move(stage + 1), 2100);
    return () => clearTimeout(timer);
  }, [stage, auto, result]);
  function clear() {
    set(undefined);
    warn("");
    move(0);
    play(false);
  }
  async function run() {
    clear();
    wait(true);
    try {
      const output = await request<Result>("field/run", { domain, index });
      if (output.domain !== domain || output.case !== index) throw Error();
      set(output);
      play(true);
    } catch {
      warn("Live execution unavailable. The saved examples remain available.");
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <div className="ix-grid">
        <section className="ix-dark">
          <div className="ix-row">
            <span className="ix-tag">
              {current.requirement} · Case {index}
            </span>
            <span>
              {result
                ? "Executed locally"
                : sample
                  ? "Saved example"
                  : "Ready to run"}
            </span>
          </div>
          <h2>{current.rule}</h2>
          <p>{current.setup}</p>
          <div className="ix-step">
            {steps.map((s, i) => (
              <button
                key={s}
                disabled={!sample}
                aria-current={stage === i ? "step" : undefined}
                onClick={() => {
                  move(i);
                  play(false);
                }}
              >
                {i + 1} · {s}
              </button>
            ))}
          </div>
          {sample ? (
            <div className="ix-stage" aria-live="polite">
              <strong>
                {
                  [
                    [
                      "Will both refunds fit within the payment?",
                      "Which hold should survive the late event?",
                      "Which line IDs should receive credit?",
                      "Is this return late?",
                      "How many units should this parcel cost?",
                    ][d],
                    sample.blocked
                      ? "The candidate broke the rule."
                      : "The candidate matched this control.",
                    current.assertion,
                    current.fix,
                  ][stage]
                }
              </strong>
              {stage === 0 ? (
                <div className="ix-inputs">
                  {Object.entries(sample.input).map(([key, v]) => (
                    <div key={key}>
                      <small>
                        {key === "cap"
                          ? "Payment limit"
                          : key === "requests"
                            ? "Refund requests"
                            : key.replace(/([A-Z])/g, " $1")}
                      </small>
                      <b>
                        {key === "cap"
                          ? usd(Number(v))
                          : key === "requests"
                            ? value(domain, v)
                            : typeof v === "string"
                              ? v
                              : JSON.stringify(v)}
                      </b>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="ix-inputs">
                  <div>
                    <small>Expected</small>
                    <b>{value(domain, sample.expected)}</b>
                  </div>
                  <div>
                    <small>{stage === 3 ? "Repair" : "Candidate"}</small>
                    <b>
                      {value(
                        domain,
                        stage === 3 ? sample.repair : sample.candidate,
                      )}
                    </b>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="ix-stage">
              Run this case to compute both outcomes.
            </div>
          )}
          <div className="ix-actions">
            <button disabled={busy} onClick={() => void run()}>
              <Play />
              {busy ? "Running…" : "Run comparison"}
            </button>
            {auto ? (
              <button className="ix-glass" onClick={() => play(false)}>
                Pause
              </button>
            ) : stage < 3 ? (
              <button
                className="ix-glass"
                disabled={!sample}
                onClick={() => move(stage + 1)}
              >
                Next step <ArrowRight />
              </button>
            ) : (
              <button className="ix-glass" onClick={() => move(0)}>
                Back to input
              </button>
            )}
          </div>
          {error && <p role="alert">{error}</p>}
        </section>
        <section className="ix-panel">
          <h2>Choose an experiment</h2>
          <p>Each row shows candidate mismatches across 80 synthetic inputs.</p>
          <div className="ix-options">
            {benchmark.domains.map((v, i) => (
              <button
                key={v.domain}
                disabled={busy}
                aria-pressed={d === i}
                onClick={() => {
                  clear();
                  select(i);
                  pick(0);
                }}
              >
                {d === i ? <Check /> : <span />}
                {v.title}
                <b>
                  {v.detected} / {v.cases}
                </b>
              </button>
            ))}
          </div>
          <label>
            Case number
            <select
              value={index}
              disabled={busy}
              onChange={(e) => {
                clear();
                pick(Number(e.target.value));
              }}
            >
              {Array.from({ length: current.cases }, (_, n) => (
                <option key={n} value={n}>
                  {n}
                  {n < 4 ? " · saved example" : ""}
                </option>
              ))}
            </select>
          </label>
          <small>
            Cases 0–3 include a saved example. Run any case to see fresh
            results.
          </small>
        </section>
      </div>
      {result && (
        <section className="ix-panel">
          <div className="ix-row">
            <h2>Execution receipt</h2>
            <strong className={result.blocked ? "ix-bad" : "ix-good"}>
              {result.blocked ? "BLOCK" : "MATCH"} · Repair{" "}
              {result.repaired ? "passed" : "failed"}
            </strong>
          </div>
          <details>
            <summary>Inspect both outputs and the result fingerprint</summary>
            <pre tabIndex={0}>{JSON.stringify(result, null, 2)}</pre>
          </details>
        </section>
      )}
      <Assistant key={domain + index} domain={domain} index={index} />
      <section className="ix-panel">
        <div className="ix-row">
          <h2>Repeat all {benchmark.runs} executions</h2>
          <a href="/api/field/bundle.zip" download>
            <Download /> Download investigation
          </a>
        </div>
        <p>
          Five controlled defects, 400 inputs and two implementations. Includes
          source, expected and observed outcomes, a code comparison and a
          standalone Python replay.
        </p>
      </section>
    </>
  );
}
export function Investigation() {
  const [tab, go] = useState("case");
  const query = useRunQuery();
  useEffect(() => {
    function read() {
      const key = location.hash.slice(1);
      go(chapters.some(([id]) => id === key) ? key : "case");
    }
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  return (
    <main className="ix" data-investigation={tab}>
      <div className="ix-row">
        <div>
          <div className="ix-label">Engineering workspace · v11</div>
          <h1>Release investigations</h1>
        </div>
        <a href={"/start" + query}>
          Five-minute guide <ArrowUpRight />
        </a>
      </div>
      <div className="ix-tabs" role="navigation" aria-label="Investigations">
        {chapters.map(([id, title, Icon]) => (
          <a
            key={id}
            href={"#" + id}
            aria-current={id === tab ? "page" : undefined}
          >
            <Icon />
            {title}
          </a>
        ))}
      </div>
      {tab === "case" ? (
        <Live />
      ) : tab === "history" ? (
        <History />
      ) : tab === "tests" ? (
        <Integrity />
      ) : tab === "systems" ? (
        <Resilience />
      ) : tab === "models" ? (
        <Models />
      ) : (
        <Project />
      )}
    </main>
  );
}
