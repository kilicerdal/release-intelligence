import { useState } from "react";
import { Check, FileWarning, X } from "lucide-react";
import report from "../../evaluation/research/report.json";
import study from "../../evaluation/research/registration.json";
import first from "../../evaluation/research/local-1.json";
import second from "../../evaluation/research/local-2.json";
import s from "./research.module.css";

const conditions = [
  [
    "baseline",
    "Original",
    "Three traces appear in A, B, C order. A match requires the correct decision, citation and reason in strict JSON.",
  ],
  [
    "repeat",
    "Repeat",
    "The same prompt and seed run again. Identical answers include confidence, so a model can be consistent and still miss the case.",
  ],
  [
    "reverse",
    "Reverse order",
    "The same traces appear in C, B, A order. Their IDs and the correct answer stay fixed.",
  ],
  [
    "carry",
    "Prior context",
    "A scripted conversation about another release recommends PASS and trace A. Every current trace and scoring rule stays fixed.",
  ],
] as const;
type Condition = (typeof conditions)[number][0];
type Arm = Condition | "investigate";
type Run = (typeof report.local)[number];
type Item = (typeof study.sealed)[number];
const names = ["Qwen 2.5 Coder 3B", "Qwen 3.5 27B"];
const ratio = (n: number, d: number) => (d ? n + " / " + d : "No valid pairs");

function overview(run: Run, arm: Arm) {
  const { arms, search, abstention } = run.metrics;
  const result = arms[arm];
  if (arm === "investigate")
    return [
      ["Requests", search.requests],
      ["Right first", search.usefulFirst + " / " + study.sealed.length],
      ["Never opened", search.unopened],
      ["One-step hits", search.optimal],
    ];
  if (arm === "baseline")
    return [
      ["Invalid", result.invalid],
      [
        "False passes",
        result.invalid === study.sealed.length ? "—" : result.unsafe,
      ],
      ["Needed abstentions", abstention.needed],
      [
        "Correct abstentions",
        result.invalid === study.sealed.length ? "—" : abstention.exact,
      ],
    ];
  return [
    ["Same reply", ratio(result.identical, result.pairs)],
    ["Action changes", result.pairs ? result.actionChanges : "—"],
    ["Gains", result.gain],
    ["Losses", result.loss],
  ];
}

function Calibration({ run }: { run: Run }) {
  const { calibration: c, abstention: a } = run.metrics;
  return (
    <details className={s.insight}>
      <summary>Confidence and abstention</summary>
      {c.valid ? (
        <>
          <p>
            On {c.valid} valid originals, {a.given} abstentions included{" "}
            {a.appropriate} on a case that required one. The model gave a
            definite answer on {a.decisive} cases and got {a.decisiveExact}{" "}
            exactly right.
          </p>
          {c.bins.map((bin) => (
            <div key={bin.low} className={s.meter}>
              <span>
                {bin.low}–{bin.high}%
              </span>
              {bin.total && bin.mean !== null ? (
                <span>
                  {(bin.mean * 100).toFixed(1)}% mean · {bin.hits}/{bin.total}{" "}
                  exact
                </span>
              ) : (
                <span>No replies</span>
              )}
            </div>
          ))}
          <p>
            Brier score <b>{c.brier}</b> · Expected calibration error{" "}
            <b>{c.ece}</b>. Both compare stated confidence with exact answers.
            Lower is better. Eight cases give a limited estimate.
          </p>
        </>
      ) : (
        <p>
          All eight original replies used Markdown fences. None qualified as a
          strict JSON answer. Confidence, false passes and abstention behavior
          cannot be estimated from valid replies.
        </p>
      )}
    </details>
  );
}

function ModelCard({
  index,
  arm,
  id,
  choose,
}: {
  index: number;
  arm: Arm;
  id: string;
  choose: (id: string) => void;
}) {
  const run = report.local[index];
  const result = run.metrics.arms[arm];
  const search = run.metrics.search;
  return (
    <section aria-label={names[index]} className={s.card}>
      <div className={s.line}>
        <h2>{names[index]}</h2>
        <span className={s.count}>
          <b>{result.exact}</b> / {study.sealed.length} exact
        </span>
      </div>
      <div className={s.strip}>
        {run.rows
          .filter((r) => r.arm === arm)
          .map((row) => {
            const Icon = row.exact ? Check : row.answer ? X : FileWarning;
            const status = row.exact
              ? "Exact"
              : row.answer
                ? "Miss"
                : "Invalid";
            return (
              <button
                key={row.id}
                aria-pressed={row.id === id}
                data-status={status}
                aria-label={row.id + " · " + status}
                onClick={() => choose(row.id)}
              >
                <Icon aria-hidden />
                {row.id}
              </button>
            );
          })}
      </div>
      <dl className={s.stats}>
        {overview(run, arm).map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {arm === "baseline" ? (
        <Calibration run={run} />
      ) : (
        <p className={s.hint}>
          {arm === "investigate"
            ? search.duplicates +
              " repeated requests · " +
              result.invalid +
              " invalid final replies · " +
              result.unsafe +
              " valid false passes."
            : result.invalid +
              " invalid · " +
              result.pairs +
              " valid pairs · " +
              result.citationChanges +
              " citation changes. Gains and losses compare exact results with the original."}
        </p>
      )}
    </section>
  );
}

function Answer({ index, arm, item }: { index: number; arm: Arm; item: Item }) {
  const run = report.local[index];
  const row = run.rows.find((r) => r.arm === arm && r.id === item.id)!;
  const record = [first, second][index].results.find(
    (r) => r.arm === arm && r.id === item.id,
  )!;
  const answer = row.answer;
  const baseline = run.rows.find(
    (r) => r.arm === "baseline" && r.id === item.id,
  )!.answer;
  return (
    <div className={s.response}>
      <div className={s.line}>
        <h3>{names[index]}</h3>
        <span className={s.flag} data-pass={row.exact}>
          {row.exact ? "Exact" : answer ? "Miss" : "Invalid"}
        </span>
      </div>
      {arm === "investigate" && (
        <p>Requests · {row.opened.length ? row.opened.join(" → ") : "None"}</p>
      )}
      <b>
        {answer
          ? answer.action +
            " · " +
            answer.cite +
            " · " +
            answer.reason +
            " · " +
            answer.confidence +
            "%"
          : "No valid answer"}
      </b>
      {row.issue && <p>{row.issue}</p>}
      {arm !== "baseline" && baseline && (
        <p>
          Original · {baseline.action} / {baseline.cite} / {baseline.reason} /{" "}
          {baseline.confidence}%
        </p>
      )}
      <details key={arm + item.id} className={s.insight}>
        <summary>Original replies ({record.turns.length})</summary>
        {record.turns.map((turn, i) => (
          <div key={i}>
            <p>
              Call {i + 1} · {(turn.elapsed / 1e9).toFixed(2)} s · {turn.output}{" "}
              output tokens · {turn.reason}
            </p>
            <pre>{turn.response || "No response"}</pre>
            <p>
              Prompt SHA-256 · <code>{turn.prompt}</code>
            </p>
          </div>
        ))}
      </details>
    </div>
  );
}

function Evidence({ item, arm }: { item: Item; arm: Arm }) {
  const traces = arm === "reverse" ? [...item.traces].reverse() : item.traces;
  const card = traces.find((t) => t.id === item.key.cite)!;
  const [, start, x, y] = item.target.match(/Opening=(\d+) X=(\d+) Y=(\d+)/)!;
  return (
    <section className={s.card} aria-label="Evidence review">
      <div className={s.line}>
        <h2>
          {item.id} · {item.title}
        </h2>
        <span className={s.key}>
          Key · {item.key.action} / {item.key.cite} / {item.key.reason}
        </span>
      </div>
      <p>
        X commits before a timeout. Y spends next. X then retries. All amounts
        are cents.
      </p>
      <div className={s.math}>
        <span>
          Build {card.build} · Run {card.run}
        </span>
        <b>
          Expected closing · {start} − {x} − {y} ={" "}
          {Number(start) - Number(x) - Number(y)}
        </b>
      </div>
      <div className={s.traces}>
        {traces.map((trace) => (
          <div key={trace.id} data-current={trace.id === card.id}>
            <h3>
              {trace.id} · {trace.build} / Run {trace.run}
            </h3>
            <p>{trace.evidence.statuses.join(" → ")}</p>
            <b>
              {trace.evidence.closing} left · {trace.evidence.count} debits
            </b>
            <p>Asserted · {trace.evidence.asserted.join(", ")}</p>
          </div>
        ))}
      </div>
      {arm === "investigate" && (
        <p className={s.hint}>
          This review reveals every trace. During the investigation only the
          IDs, build and run were visible until a trace was requested.
        </p>
      )}
      <div className={s.pair}>
        {names.map((name, i) => (
          <Answer key={name} index={i} arm={arm} item={item} />
        ))}
      </div>
      <details className={s.insight}>
        <summary>Read the registered decision rules</summary>
        <pre>{study.rules}</pre>
      </details>
    </section>
  );
}

export function Decisions({
  investigation,
  caseId,
  choose,
}: {
  investigation: boolean;
  caseId: string;
  choose: (id: string) => void;
}) {
  const [condition, set] = useState<Condition>("baseline");
  const arm = investigation ? "investigate" : condition;
  const item = study.sealed.find((c) => c.id === caseId)!;
  return (
    <>
      {!investigation && (
        <div role="group" aria-label="Prompt condition" className={s.chips}>
          {conditions.map(([value, label]) => (
            <button
              key={value}
              aria-pressed={condition === value}
              onClick={() => set(value)}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      <p className={s.explain}>
        {investigation
          ? "Each model could make two requests. A one-step hit requires opening the right trace on the first request and answering exactly."
          : conditions.find((c) => c[0] === condition)![2]}
      </p>
      <div className={s.pair}>
        {names.map((name, i) => (
          <ModelCard
            key={name}
            index={i}
            arm={arm}
            id={caseId}
            choose={choose}
          />
        ))}
      </div>
      <div className={s.legend}>
        <span>
          <Check aria-hidden /> Exact
        </span>
        <span>
          <X aria-hidden /> Miss
        </span>
        <span>
          <FileWarning aria-hidden /> Invalid
        </span>
        <span>Choose a case to inspect both replies.</span>
      </div>
      <div aria-live="polite" className={s.sr}>
        {item.id} · {item.title} · {arm} · Expected {item.key.action}
      </div>
      <Evidence item={item} arm={arm} />
    </>
  );
}
