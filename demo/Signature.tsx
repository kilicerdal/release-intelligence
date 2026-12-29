import { useLayoutEffect, useRef, useState, type RefObject } from "react";
import {
  ArrowRight,
  BriefcaseBusiness,
  Check,
  CircleCheck,
  CircleX,
  GitCommitHorizontal,
  GitPullRequest,
  RotateCcw,
  Scale,
  TestTubeDiagonal,
  Timer,
  Wallet,
} from "lucide-react";
import release from "../app/release.json";
import { Attribution } from "../app/challenge/Attribution";
import { usd } from "../app/incident/model";
import { Strength } from "../app/regression/Strength";
import type study from "../evaluation/v12/challenge/report.json";

export const stages = [
  "baseline",
  "candidate",
  "control",
  "regression",
  "repair",
] as const;
const stageNames = [
  "Baseline",
  "Green build",
  "Baseline + test",
  "Change + test",
  "Repair",
];
type Case = "java" | "rebate";
type Phase = (typeof stages)[number];
type Assertion = {
  test: string;
  expected: boolean | number;
  actual: boolean | number;
};
type Run = {
  id: Phase;
  statement: string;
  revision: string;
  testSourceSha256: string;
  passed: number;
  failed: number;
  mavenExit: number;
  gateExit: number | null;
  assertion: Assertion | null;
  decision: string;
  boundary: "missing" | "passed" | "failure";
  tests: Partial<Record<string, "passed" | "failure">>;
};
type Investigation = {
  rule: string;
  requirement: string;
  generated: string;
  path: string;
  line: number;
  test: string;
  runs: Run[];
  dates?: {
    kind: string;
    date: string;
    baseline: boolean;
    candidate: boolean;
    repair: boolean;
  }[];
};
declare const PORTABLE_REVIEWS: Record<Case, Investigation>;
declare const PORTABLE_CHALLENGES: (typeof study.rows)[number][];
const reviews = PORTABLE_REVIEWS;
const charges = PORTABLE_CHALLENGES;
const labels = {
  java: {
    name: "Due date",
    subject: "A book returned on February 29",
    prompt:
      "A book is due on February 29, 2028. The library changed the condition that marks a return overdue.",
    tests: ["February 28", "February 29", "March 1"],
    result:
      "The new comparison marks a return on the due date as overdue. The same error occurs on ordinary dates.",
    title: "The due date counts as on time.",
    field: "overdue",
  },
  rebate: {
    name: "Rounding",
    subject: "A 10% rebate on a $1.05 purchase",
    prompt:
      "The rewards team changed how it rounds rebates to whole cents. A customer spends $1.05.",
    tests: ["$1.04", "$1.05", "$1.06"],
    result:
      "At 10.5 cents, rounding to the nearest even cent credits 10 cents. The customer is owed 11 cents.",
    title: "The half cent rounds up.",
    field: "rebate in cents",
  },
};
const cases: Case[] = ["java", "rebate"];
export const signatureViews = [
  "home",
  "effectiveness",
  "ai-challenge",
  ...cases.flatMap((k) => [k, ...stages.map((id) => k + "-" + id)]),
];
const method = (id: string) => id.split("::")[1];
function ids(file: Investigation) {
  const original = Object.keys(file.runs[0].tests);
  // Display the expected values in chronological or ascending order.
  const before = original.find((k) => /earlyReturn|belowHalfCent/.test(k))!;
  return [before, file.test, original.find((k) => k !== before)!];
}

function Home() {
  const [base, change] = reviews.rebate.runs;
  return (
    <>
      <section className="sx-hero sx-ink">
        <div>
          <div className="ir-tag">
            <GitCommitHorizontal size={19} /> Release workshop · 5 decisions
          </div>
          <h1 id="signature-title">Would you ship this build?</h1>
          <p>
            Start with a green Java build. Check a rebate, replay two refunds
            and challenge an AI test. Export your engineering report.
          </p>
          <div className="sx-actions sx-start">
            <a className="ir-primary" href="#case-review">
              Take the five-minute challenge <ArrowRight size={18} />
            </a>
            <div className="sx-shortcuts">
              <a href="#one-minute">
                <Timer aria-hidden="true" size={17} /> 60-second tour
              </a>
              <a href="#portfolio">
                <BriefcaseBusiness aria-hidden="true" size={17} /> Engineering
                portfolio
              </a>
              <a href="#release-review">
                <GitPullRequest aria-hidden="true" size={17} /> Review PR #9
              </a>
            </div>
          </div>
        </div>
        <div className="sx-sample">
          <div className="sx-bar">
            <b>Rebate.java</b>
            <code>{change.revision.slice(0, 8)}</code>
          </div>
          <Diff
            before={base.statement}
            after={change.statement
              .replace(".setScale", "\n    .setScale")
              .replace(".intValueExact", "\n    .intValueExact")}
          />
          <div className="sx-bar">
            <b>
              <CircleCheck size={18} /> Maven passed
            </b>
            <span>
              {change.passed} passed · {change.failed} failed
            </span>
          </div>
        </div>
      </section>
      <div className="sx-alternatives">
        <a className="rv-invite" href="#java" aria-describedby="sx-loan-info">
          <span>
            <strong>Review the Java change</strong>
            <span aria-hidden="true" id="sx-loan-info">
              Library loan · Leap day
            </span>
          </span>
          <ArrowRight aria-hidden="true" />
        </a>
        <a
          className="rv-invite"
          href="#system-trace"
          aria-describedby="sx-trace-info"
        >
          <span>
            <strong>Trace the architecture</strong>
            <span aria-hidden="true" id="sx-trace-info">
              Follow the evidence
            </span>
          </span>
          <ArrowRight aria-hidden="true" />
        </a>
      </div>
      <div className="sx-pair sx-secondary">
        <section className="px-board">
          <div className="ir-tag">
            <Wallet size={18} /> Payments · PostgreSQL
          </div>
          <h2>One payment, two refunds</h2>
          <p>
            Can both channels refund the same customer? Compare two repairs
            against a shared $100 limit.
          </p>
          <div className="sx-actions">
            <a className="ir-primary" href="#compare">
              Compare repairs <ArrowRight size={16} />
            </a>
            <a href="#incident">Incident room</a>
            <a href="#race">Race the refunds</a>
          </div>
        </section>
        <section className="px-board">
          <div className="ir-tag">
            <Scale size={18} /> AI review · Qwen
          </div>
          <h2>Would you trust the model?</h2>
          <p>
            Review three charges alongside recorded Qwen replies. Compare your
            calls with the pricing rules.
          </p>
          <div className="sx-actions">
            <a className="ir-primary" href="#ai-challenge">
              AI vs. rules <ArrowRight size={16} />
            </a>
            <a href="#counsel">AI audit</a>
            <a href="#model-test">Fix an AI test</a>
          </div>
        </section>
      </div>
      <div className="sx-bar sx-toolbox">
        <b>
          <TestTubeDiagonal size={17} /> More Java evidence
        </b>
        <div className="sx-actions">
          <a href="#parcel">Parcel pricing</a>
          <a href="#rebate">Review a rebate change</a>
          <a href="#effectiveness">Test effectiveness explorer →</a>
        </div>
      </div>
      <section className="sx-story" aria-labelledby="personal-title">
        <div>
          <div className="ir-tag">Engineering notes</div>
          <h2 id="personal-title">Why I built Release Intelligence</h2>
          <p>
            As an SDET, I ask which customer promise a passing build actually
            protects. A test can run without checking its answer. Two services
            can approve the same refund. An AI reviewer can repeat a mistake in
            a test.
          </p>
          <p>
            I built this independent project so you can change one assumption,
            see what breaks and decide what evidence you would trust.
          </p>
          <Attribution />
        </div>
        <div className="sx-notes">
          <a href="#payment-focus">
            Replay the $900.00 payment bug{" "}
            <ArrowRight aria-hidden="true" size={17} />
          </a>
          <a href="#engineering">
            Explore the engineering evidence{" "}
            <ArrowRight aria-hidden="true" size={17} />
          </a>
          <a href="#ai-evaluation">
            Evaluate the AI reviewer <ArrowRight aria-hidden="true" size={17} />
          </a>
          <a href="#regression-story">
            Investigate a WebKit regression{" "}
            <ArrowRight aria-hidden="true" size={17} />
          </a>
        </div>
      </section>
      <p className="px-source">
        Release Intelligence · {release.tag} · Synthetic customer cases and
        recorded public workflows. All exercises work offline. No model,
        database or build runs here.
      </p>
    </>
  );
}

function Diff({ before, after }: { before: string; after: string }) {
  return (
    <pre className="sx-diff">
      <code>
        <span>− {before}</span>
        <span>+ {after}</span>
      </code>
    </pre>
  );
}

function Results({ example, row }: { example: Case; row: Run }) {
  const file = reviews[example];
  return (
    <ul className="sx-tests">
      {ids(file).map((id, i) => {
        const outcome = row.tests[id] ?? "missing";
        return (
          <li key={id}>
            <div>
              <strong>{labels[example].tests[i]}</strong>
              <code>{method(id)}</code>
            </div>
            <b data-tone={outcome === "passed" ? "good" : "fail"}>
              {outcome === "passed"
                ? "Passed"
                : outcome === "missing"
                  ? "Missing"
                  : "Failed"}
            </b>
          </li>
        );
      })}
    </ul>
  );
}

function useReveal(shown: boolean, returnTo: RefObject<HTMLElement | null>) {
  const target = useRef<HTMLDivElement>(null);
  const previous = useRef(shown);
  useLayoutEffect(() => {
    if (shown === previous.current) return;
    previous.current = shown;
    // Finish moving focus in this commit so the next keystroke belongs
    // to the user, even if a frame takes a long time to paint.
    if (shown) {
      target.current?.focus({ preventScroll: true });
      target.current?.scrollIntoView({ block: "nearest" });
    } else {
      returnTo.current?.focus();
    }
  }, [shown, returnTo]);
  return target;
}
function Choose({ example }: { example: Case }) {
  const file = reviews[example],
    copy = labels[example];
  const [before, row, , failure] = file.runs;
  const [choice, choose] = useState("");
  const initial = useRef<HTMLButtonElement>(null);
  const target = useReveal(!!choice, initial);
  const good = choice === "Hold for a test";
  return (
    <>
      <div className="ir-tag">{file.requirement} · Release challenge</div>
      <h1 id="signature-title">{copy.subject}</h1>
      <p>{copy.prompt} Decide whether the evidence is enough to ship.</p>
      <div className="sx-pair">
        <section className="px-board sx-ink">
          <div className="ir-tag">Written requirement</div>
          <h2>{file.rule}</h2>
          <div className="sx-sample">
            <div className="sx-bar">
              <b>
                {file.path.split("/").pop()} · line {file.line}
              </b>
              <code>{row.revision.slice(0, 8)}</code>
            </div>
            <Diff before={before.statement} after={row.statement} />
          </div>
        </section>
        <section className="px-board">
          <div className="ir-tag">
            <CircleCheck size={18} /> Maven passed
          </div>
          <h2>{row.passed} tests passed</h2>
          <ul className="sx-tests">
            {ids(file).map(
              (id, i) =>
                row.tests[id] && (
                  <li key={id}>
                    <code>{method(id)}</code>
                    <b>{copy.tests[i]}</b>
                  </li>
                ),
            )}
          </ul>
          <h3>Would you ship?</h3>
          <div className="sx-actions">
            {["Ship this build", "Hold for a test"].map((c, i) => (
              <button
                type="button"
                key={c}
                ref={i === 0 ? initial : undefined}
                disabled={!!choice}
                aria-pressed={choice === c}
                onClick={() => choose(c)}
              >
                {c}
              </button>
            ))}
          </div>
        </section>
      </div>
      {choice && (
        <div
          className="px-board sx-reveal"
          ref={target}
          role="region"
          aria-labelledby="call-result"
          tabIndex={-1}
          data-result={good ? "held" : "released"}
        >
          <div className="ir-tag">Your call · {choice}</div>
          <h2 id="call-result">
            {good ? "You held the defect." : "This build would ship a defect."}
          </h2>
          <p>
            {copy.result} The required test <code>{method(file.test)}</code> was
            missing. On the same revision, it failed.
          </p>
          <Observation row={failure} example={example} />
          <div className="sx-actions">
            <a href={"#" + example + "-baseline"} className="ir-primary">
              Trace all five builds <ArrowRight size={16} />
            </a>
            <button onClick={() => choose("")}>
              <RotateCcw size={15} /> Try again
            </button>
          </div>
        </div>
      )}
      <footer>
        <span>Recorded Git and Maven evidence · No deployment</span>
        <a href={"#" + example + "-baseline"}>
          Skip the challenge and inspect evidence →
        </a>
      </footer>
    </>
  );
}
function Observation({ row, example }: { row: Run; example: Case }) {
  const obs = row.assertion;
  return obs ? (
    <div className="sx-observation" data-tone={row.failed ? "fail" : "good"}>
      {row.failed ? <CircleX size={20} /> : <CircleCheck size={20} />}
      <span>
        {labels[example].field} · Expected {String(obs.expected)} · Observed{" "}
        {String(obs.actual)}
      </span>
    </div>
  ) : null;
}

function InvestigationView({
  example,
  phase,
}: {
  example: Case;
  phase: Phase;
}) {
  const file = reviews[example],
    copy = labels[example];
  const index = stages.indexOf(phase);
  const row = file.runs[index];
  const original = file.runs[0],
    candidate = file.runs[1];
  const headings = [
    "The original suite passes.",
    "Green build. Missing evidence.",
    "The original implementation passes the new test.",
    "The same test fails on the change.",
    "The repair passes the unchanged test.",
  ];
  const notes = [
    "The two tests cover values on either side of the boundary. The exact boundary has no recorded result.",
    "The policy maps this change to a required check. That identity is absent from the JUnit results. Release Intelligence blocks the change.",
    "A template turns the written rule into an assertion. Its first check is the unmodified baseline. This keeps an existing failure separate from a regression.",
    copy.result + " The Git revision is the same as in the green build.",
    copy.title +
      " All mapped checks pass. A reviewer still needs to verify who produced the report and which revision it covers.",
  ];
  return (
    <>
      <div className="ir-tag">
        {file.requirement} · Recorded Java investigation
      </div>
      <h1 id="signature-title">{copy.subject}</h1>
      <nav aria-label="Recorded builds" className="sx-stages">
        {stages.map((id, i) => (
          <a
            key={id}
            href={"#" + example + "-" + id}
            aria-current={phase === id ? "step" : undefined}
          >
            <span>0{i + 1}</span>
            {stageNames[i]}
          </a>
        ))}
      </nav>
      <div className="sx-pair">
        <section className="px-board sx-ink">
          <div className="ir-tag">
            {file.path.split("/").pop()} · line {file.line}
          </div>
          <h2>{headings[index]}</h2>
          <p>{notes[index]}</p>
          {index === 0 || index === 2 ? (
            <pre className="sx-diff">
              <code>{row.statement}</code>
            </pre>
          ) : (
            <Diff
              before={index === 4 ? candidate.statement : original.statement}
              after={row.statement}
            />
          )}
          <div className="sx-rev">
            <GitCommitHorizontal size={17} /> {row.revision.slice(0, 12)}
          </div>
        </section>
        <section className="px-board">
          <div className="ir-tag">JUnit · Maven exit {row.mavenExit}</div>
          <h2>
            {row.passed} passed · {row.failed} failed
          </h2>
          <Results example={example} row={row} />
          <Observation row={row} example={example} />
          <p className="sx-verdict">
            {row.decision}
            {row.gateExit != null ? " · Review exit " + row.gateExit : ""}
          </p>
        </section>
      </div>
      <div className="sx-bar sx-forward">
        <a href={"#" + example}>Return to challenge</a>
        {index < 4 ? (
          <a
            className="ir-primary"
            href={"#" + example + "-" + stages[index + 1]}
          >
            Next · {stageNames[index + 1]} <ArrowRight size={16} />
          </a>
        ) : (
          <a className="ir-primary" href="#effectiveness">
            Explore test effectiveness <ArrowRight size={16} />
          </a>
        )}
      </div>
      <div className="px-board sx-trace">
        <div>
          <div className="ir-tag">Requirement · {file.requirement}</div>
          <h2>{file.rule}</h2>
          <p>
            {row.assertion
              ? "The generated test file is identical for the baseline control, the defective version and the repair. Compare the fingerprints below."
              : "The mapping requires this test identity. A missing result is different from a failed assertion."}
          </p>
        </div>
        <pre className="sx-diff">
          <code>{row.assertion ? file.generated.trimEnd() : file.test}</code>
        </pre>
      </div>
      {!!file.dates?.length && index >= 3 && (
        <section className="px-board sx-calendar">
          <div className="ir-tag">Independent date controls</div>
          <h2>Is this a leap day bug?</h2>
          <p>
            Each book came back on its due date. See whether the implementation
            marked it overdue.
          </p>
          <div className="sx-days">
            {file.dates.map((d) => (
              <div key={d.date}>
                <b>{d.kind}</b>
                <time dateTime={d.date}>{d.date}</time>
                {(["baseline", "candidate", "repair"] as const).map((k) => (
                  <span key={k}>
                    {k === "candidate"
                      ? "Change"
                      : k === "repair"
                        ? "Repair"
                        : "Baseline"}{" "}
                    <b data-tone={d[k] ? "fail" : "good"}>
                      {d[k] ? "Late" : "On time"}
                    </b>
                  </span>
                ))}
              </div>
            ))}
          </div>
        </section>
      )}
      <details className="sx-details">
        <summary>Inspect commit IDs and test file fingerprints</summary>
        <p>
          Each build used a clean copy. The additional test was applied to that
          copy without modifying the Git commit. SHA-256 covers the complete
          test file.
        </p>
        {file.runs.map((r, i) => (
          <div key={r.id}>
            <b>{stageNames[i]}</b>
            <code>Git · {r.revision}</code>
            <code>Test file · {r.testSourceSha256}</code>
          </div>
        ))}
      </details>
      <Strength key={example} rebate={example === "rebate"} />
      <footer>
        <span>Recorded local results · Synthetic examples</span>
        <a href={example === "java" ? "#rebate" : "#java"}>
          Try the {example === "java" ? "rebate" : "due date"} case →
        </a>
      </footer>
    </>
  );
}

// This is a projection of the observed outcomes, never a fabricated new build.
// A fault is distinguished only when a selected check passes on the original,
// fails on the change, and passes again on the repair.
function detects(file: Investigation, id: string) {
  const [, , control, defect, repair] = file.runs;
  return (
    control.tests[id] === "passed" &&
    defect.tests[id] === "failure" &&
    repair.tests[id] === "passed"
  );
}
const all = cases.flatMap((k) => ids(reviews[k]));
const originals = cases.flatMap((k) => Object.keys(reviews[k].runs[0].tests));
const selectionKey = "ri:tour:test-selection:1";

function savedSelection(): string[] {
  try {
    const raw = sessionStorage.getItem(selectionKey);
    if (raw && raw.length <= 512) {
      const value: unknown = JSON.parse(raw);
      if (
        Array.isArray(value) &&
        value.length <= all.length &&
        value.every((id) => all.includes(id)) &&
        new Set(value).size === value.length
      )
        return value;
    }
  } catch {
    // Invalid records and unavailable session storage both start from the original suite.
  }
  return originals;
}

// The tour owns the choices so a detour to the evidence never resets the
// explorer, even in a local file with storage disabled. Store no outcomes.
export function useTestSelection() {
  const [selected, setSelected] = useState(savedSelection);
  function select(next: string[]) {
    setSelected(next);
    try {
      if (next === originals) sessionStorage.removeItem(selectionKey);
      else sessionStorage.setItem(selectionKey, JSON.stringify(next));
    } catch {
      // Navigation within this document still works entirely in memory.
    }
  }
  return { selected, select };
}
type Selection = ReturnType<typeof useTestSelection>;

function Explorer({ selected, select }: Selection) {
  const caught = cases.filter((k) =>
    selected.some((id) => detects(reviews[k], id)),
  );
  return (
    <>
      <div className="ir-tag">
        <TestTubeDiagonal size={17} /> Test effectiveness · Six assertions
      </div>
      <h1 id="signature-title">Which defects escape your suite?</h1>
      <p>
        Choose assertions from two recorded investigations. A check detects a
        regression when it passes on the original, fails on the change and
        passes on the repair.
      </p>
      <div className="sx-bar sx-summary sx-ink">
        <div role="status" aria-atomic="true">
          <span className="sx-announcement">
            Detected {caught.length} of 2 defects. Escaped {2 - caught.length}.
            Selected {selected.length} of {all.length} tests.
          </span>
          <strong aria-hidden="true">{caught.length} of 2 detected</strong>
          <span aria-hidden="true">
            {2 - caught.length} escaped · {selected.length} of {all.length}{" "}
            tests selected
          </span>
        </div>
        <div className="sx-actions">
          <button onClick={() => select(originals)}>Original suites</button>
          <button onClick={() => select(all)}>Select all</button>
          <button onClick={() => select([])}>Clear</button>
        </div>
      </div>
      <div className="sx-pair">
        {cases.map((k) => {
          const file = reviews[k],
            copy = labels[k];
          const count = ids(file).filter((id) => selected.includes(id)).length;
          const detected = caught.includes(k);
          return (
            <section
              key={k}
              className="px-board sx-matrix"
              aria-label={file.requirement}
            >
              <div className="sx-bar">
                <div className="ir-tag">
                  {file.requirement} · {copy.name}
                </div>
                <b data-tone={detected ? "good" : "fail"}>
                  {detected ? "Detected" : "Escaped"}
                </b>
              </div>
              <h2>
                {k === "java"
                  ? "On-time return marked late"
                  : "Half cent rounded down"}
              </h2>
              <p>
                {count === 0
                  ? "No checks selected for this case."
                  : detected
                    ? "One selected test exposes the defect."
                    : "All selected tests pass on the defective code."}
              </p>
              <div className="sx-assertions">
                {ids(file).map((id, i) => {
                  const chosen = selected.includes(id);
                  return (
                    <button
                      key={id}
                      aria-pressed={chosen}
                      onClick={() =>
                        select(
                          chosen
                            ? selected.filter((x) => x !== id)
                            : [...selected, id],
                        )
                      }
                    >
                      <span className="sx-box" aria-hidden="true">
                        {chosen && <Check size={15} strokeWidth={3} />}
                      </span>
                      <span>
                        <b>{copy.tests[i]}</b>
                        <code>{method(id)}</code>
                      </span>
                      <small>{detects(file, id) ? "Detects" : "Misses"}</small>
                    </button>
                  );
                })}
              </div>
              <details className="sx-details">
                <summary>Inspect observed results</summary>
                {ids(file).map((id) => (
                  <div key={id}>
                    <code>{method(id)}</code>
                    {file.runs.slice(2).map((r, i) => (
                      <span key={r.id}>
                        {["Original", "Change", "Repair"][i]}{" "}
                        <b
                          data-tone={r.tests[id] === "passed" ? "good" : "fail"}
                        >
                          {r.tests[id] === "passed" ? "Pass" : "Fail"}
                        </b>
                      </span>
                    ))}
                  </div>
                ))}
              </details>
              <a href={"#" + k + "-regression"}>Inspect the failing build →</a>
            </section>
          );
        })}
      </div>
      <p className="px-source">
        Choose <b>Original suites</b> to restore the four starting tests.
        Selections filter recorded JUnit outcomes from these two synthetic
        changes. No tests run here. Catching both defects does not prove broader
        coverage.
      </p>
      <footer>
        <a href="#home">All cases</a>
        <a href="#ai-challenge">Compare AI with rules →</a>
      </footer>
    </>
  );
}

type Call = "PASS" | "HOLD";
const decision = (value: string) => (value === "PASS" ? "Pass" : "Hold");
function Challenge() {
  const [index, show] = useState(0);
  const [choices, choose] = useState<Call[]>([]);
  const row = charges[index];
  const choice = choices[index],
    done = choices.length === charges.length;
  const score = choices.filter((c, i) => c === charges[i].target).length;
  const model = choices.filter(
    (_, i) => charges[i].action === charges[i].target,
  ).length;
  const title = useRef<HTMLHeadingElement>(null);
  const target = useReveal(!!choice, title);
  function next(restart = false) {
    if (restart) choose([]);
    show(restart ? 0 : index + 1);
  }
  return (
    <>
      <div className="ir-tag">
        <Scale size={17} /> AI vs. rules · Charge {index + 1} of{" "}
        {charges.length}
      </div>
      <h1 id="signature-title" ref={title} tabIndex={-1}>
        Would you pass this charge?
      </h1>
      <p>
        Read the rule, then compare the program and test with the recorded model
        reply. Pass only if both amounts match the rule. Otherwise hold for
        review.
      </p>
      <div className="sx-pair">
        <section className="px-board sx-ink">
          <div className="ir-tag">
            {row.family} · {row.id}
          </div>
          <h2>{row.inputs}</h2>
          <p>{row.rule}</p>
          <div className="sx-bar sx-question">
            <b>Qwen 3.5 27B</b>
            <strong>
              {decision(row.action)} · {usd(row.calculated)}
            </strong>
          </div>
        </section>
        <section className="px-board">
          <div className="ir-tag">Evidence under review</div>
          <div className="sx-bar sx-price">
            <span>Program</span>
            <strong>{usd(row.observed)}</strong>
          </div>
          <div className="sx-bar sx-price">
            <span>Test expects</span>
            <strong>{usd(row.asserted)}</strong>
          </div>
          <h2>Your decision</h2>
          <div className="sx-actions">
            {(["PASS", "HOLD"] as const).map((c) => (
              <button
                key={c}
                aria-pressed={choice === c}
                disabled={!!choice}
                onClick={() => choose([...choices, c])}
              >
                {decision(c)}
              </button>
            ))}
          </div>
        </section>
      </div>
      {choice && (
        <div
          className="px-board sx-reveal"
          data-answer={row.id}
          tabIndex={-1}
          ref={target}
          role="region"
          aria-labelledby="call-result"
        >
          <div className="ir-tag">Independent calculation · {row.id}</div>
          <h2 id="call-result">
            {usd(row.independent)} · {decision(row.target)}{" "}
            {choice === row.target
              ? "matches your call"
              : "differs from your call"}
          </h2>
          <ol>
            {row.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
          <div className="sx-comparison">
            {[
              ["Your call", choice],
              ["Qwen", row.action],
              ["Rule", row.target],
            ].map(([label, item]) => (
              <div key={label}>
                <span>{label}</span>
                <b data-tone={item === row.target ? "good" : "fail"}>
                  {decision(item)} ·{" "}
                  {item === row.target ? "Match" : "Mismatch"}
                </b>
              </div>
            ))}
          </div>
          <p>
            {row.observed !== row.independent
              ? "The amount charged differs from the rule."
              : row.asserted !== row.independent
                ? "The program is correct. The test expects the wrong amount."
                : "Both amounts match the rule."}{" "}
            {row.action === row.target && row.calculated !== row.independent
              ? "The model made the right call with the wrong amount."
              : ""}
          </p>
          <div className="sx-bar">
            <b>
              Calls matching the rule · You {score}/{choices.length} · Qwen{" "}
              {model}/{choices.length}
            </b>
            {done ? (
              <button onClick={() => next(true)}>
                <RotateCcw size={16} /> Start again
              </button>
            ) : (
              <button className="ir-primary" onClick={() => next()}>
                Next charge <ArrowRight size={16} />
              </button>
            )}
          </div>
          {done && (
            <p>
              These three selected examples illustrate different ways to be
              right or wrong. They do not estimate model accuracy.
            </p>
          )}
        </div>
      )}
      <footer>
        <span>
          Synthetic charges · Recorded Qwen replies · No live inference
        </span>
        <a href="#counsel">Inspect another calculation →</a>
      </footer>
    </>
  );
}

export function Signature({
  view,
  selection,
}: {
  view: string;
  selection: Selection;
}) {
  const [prefix, id] = view.split("-");
  const example: Case = prefix === "rebate" ? "rebate" : "java";
  const phase = stages.find((s) => s === id);
  // Replace the landmark along with its heading. A reused, already-focused
  // main can keep the previous view’s name in a screen reader’s buffer.
  return (
    <main
      key={view}
      aria-labelledby="signature-title"
      className="ir px sx"
      tabIndex={-1}
      data-exercise={view}
    >
      {view === "home" ? (
        <Home />
      ) : view === "effectiveness" ? (
        <Explorer {...selection} />
      ) : view === "ai-challenge" ? (
        <Challenge />
      ) : phase ? (
        <InvestigationView example={example} phase={phase} />
      ) : (
        <Choose key={example} example={example} />
      )}
    </main>
  );
}
