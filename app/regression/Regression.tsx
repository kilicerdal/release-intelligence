"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  ArrowDownToLine,
  CheckCircle2,
  CircleDashed,
  CircleX,
  FileCode2,
  GitCommitHorizontal,
} from "lucide-react";
import loan from "../../evaluation/v12.11/regression.json";
import rebate from "../../evaluation/v12.11/rebate.json";
import { Top, useRunQuery } from "../release";
import { Strength } from "./Strength";
import ui from "./regression.module.css";

const stages = [
  ["Baseline", "Inspect the change"],
  ["Green build", "See the generated test"],
  ["Control", "Test the changed revision"],
  ["Failing test", "Inspect the repair"],
  ["Repair", "Return to the green build"],
];

const scenarios = [
  {
    report: loan,
    label: "Due date",
    title: "The leap day regression",
    prefix: "",
    unit: "Return policy · 2028",
    scope: "return date",
    cells: [
      ["Feb", "28", "Before", "earlyReturn"],
      ["Feb", "29", "Due date", "dueDayIsInclusive"],
      ["Mar", "01", "After", "firstLateDay"],
    ],
    steps: [
      [
        "Two tests cover the days on either side.",
        "A return becomes late after the due date. The original suite checks the day before and the day after.",
      ],
      [
        "Two tests passed. Leap day was missing.",
        "The new condition includes the due date. Both existing tests pass. The requirement map asks for one more check before release.",
      ],
      [
        "The original handles the due date correctly.",
        "First, run the new assertion against the original code. It accepts the on-time return. The next build uses these same three tests on the changed revision.",
      ],
      [
        "An on-time return was marked late.",
        "The changed code rejects a return on February 29. Only the due-date assertion fails. The same defect appears on ordinary dates.",
      ],
      [
        "The same test passed after the fix.",
        "A strict comparison accepts the due date. The tests are identical to those on the original and changed code.",
      ],
    ],
    gap: "The rule requires a check for a return on February 29. February 28 and March 1 cannot reveal how the method handles equality.",
    method:
      "The template reads the last on-time date from the contract. It expects the overdue flag to be false.",
  },
  {
    report: rebate,
    label: "Rebate rounding",
    title: "The missing rebate cent",
    prefix: "rebate-",
    unit: "10% rebate · Purchases in cents",
    scope: "purchase amount",
    cells: [
      ["¢", "104", "Below", "belowHalfCent"],
      ["¢", "105", "Tie", "roundHalfUp"],
      ["¢", "106", "Above", "aboveHalfCent"],
    ],
    steps: [
      [
        "One cent separates the two rebates.",
        "For nonnegative purchases, the original method adds five cents before dividing by ten. The tests cover rebates of 10.4 and 10.6 cents.",
      ],
      [
        "Both tests passed. The tie was missing.",
        "Half-even and half-up agree on either side of 10.5 cents. The new decimal calculation changes which way this exact tie rounds.",
      ],
      [
        "The original pays eleven cents.",
        "The generated test applies the written rounding rule to a purchase of 105 cents. The original calculation rounds 10.5 cents up.",
      ],
      [
        "Half-even cost the customer one cent.",
        "At 10.5 cents, the nearest even integer is 10. The policy requires rounding up. The two neighboring purchases still pass.",
      ],
      [
        "Half-up restores the missing cent.",
        "Only the rounding mode changed. All three purchases now match the policy using the same expanded suite.",
      ],
    ],
    gap: "At half a cent, the policy requires rounding up. A purchase of 105 cents gives an exact tie with an even lower neighbor.",
    method:
      "The template computes a quotient and remainder in integer cents from the contract. A half-cent remainder rounds up.",
  },
];
function phase() {
  const selected = location.hash.slice(1);
  const scenario = selected.startsWith("rebate-") ? 1 : 0;
  const { report, prefix } = scenarios[scenario];
  const i = report.runs.findIndex((row) => prefix + row.id === selected);
  return { scenario, index: i < 0 ? 1 : i };
}

function Calendar() {
  return (
    <section className={ui.calendar} aria-labelledby="calendar-title">
      <div>
        <span className={ui.kicker}>Calendar controls</span>
        <h2 id="calendar-title">Was this specific to leap day?</h2>
        <p>
          The change marks every due date we tried as late. All three builds
          also accepted the day before and rejected the following day.
        </p>
        <p>
          36 separate observations on compiled Java classes. These checks are
          outside the JUnit counts.
        </p>
      </div>
      <table>
        <caption className="sr-only">
          Return on each due date by revision
        </caption>
        <thead>
          <tr>
            <th scope="col">Due date</th>
            <th scope="col">Original</th>
            <th scope="col">Change</th>
            <th scope="col">Repair</th>
          </tr>
        </thead>
        <tbody>
          {loan.dates.map((d) => (
            <tr key={d.date}>
              <th scope="row">
                {d.kind}
                <time dateTime={d.date}>
                  {new Date(d.date + "T00:00:00Z").toLocaleDateString("en-GB", {
                    day: "numeric",
                    month: "short",
                    year: "numeric",
                    timeZone: "UTC",
                  })}
                </time>
              </th>
              {(["baseline", "candidate", "repair"] as const).map((key) => (
                <td key={key} data-late={d[key]}>
                  {d[key] ? "Late" : "On time"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export function Regression() {
  const query = useRunQuery();
  const [{ index, scenario }, select] = useState({ index: 1, scenario: 0 });
  useEffect(() => {
    const sync = () => select(phase());
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);
  const current = scenarios[scenario];
  const { report, steps, prefix } = current;
  const { runs } = report;
  const row = runs[index];
  const [heading, explanation] = steps[index];
  const next = stages[index][1];
  const previous = index === 1 ? runs[0] : index === 4 ? runs[1] : null;
  const file = report.path.split("/").at(-1)!;
  function choose(i: number, focus = false, to = scenario) {
    const target = scenarios[to];
    const hash = target.prefix + target.report.runs[i].id;
    if (location.hash !== "#" + hash) location.hash = hash;
    select({ index: i, scenario: to });
    if (focus)
      requestAnimationFrame(() => {
        document
          .getElementById("regression-heading")
          ?.focus({ preventScroll: true });
        document
          .getElementById("regression-board")
          ?.scrollIntoView({ block: "start" });
      });
  }
  return (
    <>
      <Top />
      <main className={ui.main} data-regression={prefix + row.id}>
        <div className={ui.heading}>
          <div>
            <Link href={"/decision" + query}>
              <ArrowLeft aria-hidden="true" /> Release decision
            </Link>
            <h1>{current.title}</h1>
            <p>
              Recorded Git and Maven runs · Synthetic cases · Java 17 target ·
              JUnit 5
            </p>
          </div>
          <a
            className={ui.download}
            href="/api/field/regression.zip"
            download="LOAN-14-investigation.zip"
          >
            <ArrowDownToLine aria-hidden="true" />
            Download investigation
          </a>
        </div>
        <div className={ui.path}>
          <div className={ui.cases} role="group" aria-label="Java case">
            {scenarios.map((value, i) => (
              <button
                key={value.label}
                type="button"
                aria-pressed={i === scenario}
                aria-controls="regression-board"
                onClick={() => choose(index, false, i)}
              >
                {value.label} <span>{value.report.requirement}</span>
              </button>
            ))}
          </div>
          <div
            className={ui.switcher}
            role="group"
            aria-label="Investigation stage"
          >
            {stages.map(([name], i) => (
              <button
                key={name}
                type="button"
                aria-pressed={i === index}
                aria-controls="regression-board"
                onClick={() => choose(i)}
              >
                <span aria-hidden="true">0{i + 1}</span>
                {name}
              </button>
            ))}
          </div>
        </div>
        <section
          id="regression-board"
          aria-labelledby="regression-heading"
          className={ui.board}
        >
          <div className={ui.story} aria-live="polite" aria-atomic="true">
            <div className={ui.status}>
              <span>{report.requirement}</span>
              <span data-state={row.decision}>{row.decision}</span>
            </div>
            <h2 id="regression-heading" tabIndex={-1}>
              {heading}
            </h2>
            <p>{explanation}</p>
            <div
              className={ui.diff}
              role="group"
              aria-label="Java implementation"
            >
              <strong>
                <FileCode2 aria-hidden="true" /> {file} · line {report.line}
              </strong>
              {previous && (
                <code data-line="removed">
                  <span className="sr-only">Removed </span>−{" "}
                  {previous.statement}
                </code>
              )}
              <code data-line={previous ? "added" : "same"}>
                {previous ? "+ " : ""}
                {row.statement}
              </code>
            </div>
          </div>
          <div className={ui.coverage}>
            <span className={ui.kicker}>{current.unit}</span>
            <h3>{report.rule}.</h3>
            <div
              className={ui.days}
              aria-label={"JUnit outcomes by " + current.scope}
              role="list"
            >
              {current.cells.map(([month, day, label, name]) => {
                const value =
                  (row.tests as Record<string, string>)[
                    report.test.split("::")[0] + "::" + name
                  ] ?? "missing";
                const Glyph =
                  value === "failure"
                    ? CircleX
                    : value === "missing"
                      ? CircleDashed
                      : CheckCircle2;
                return (
                  <div role="listitem" key={label} data-outcome={value}>
                    <small>{label}</small>
                    <strong>
                      {scenario ? (
                        day + month
                      ) : (
                        <>
                          {day} <span>{month}</span>
                        </>
                      )}
                    </strong>
                    <b>
                      <Glyph aria-hidden="true" />
                      {value === "failure"
                        ? "Failed"
                        : value === "missing"
                          ? "Untested"
                          : "Passed"}
                    </b>
                  </div>
                );
              })}
            </div>
            <div className={ui.results}>
              {row.assertion && (
                <>
                  <span>Expected → observed</span>
                  <strong data-comparison={row.boundary}>
                    {String(row.assertion.expected)} →{" "}
                    {String(row.assertion.actual)}
                  </strong>
                </>
              )}
              <span>JUnit result</span>
              <strong>
                {row.passed} passed · {row.failed} failed
              </strong>
              <span>Maven exit</span>
              <strong>{row.mavenExit}</strong>
              <span>CLI exit</span>
              <strong>
                {row.gateExit === null
                  ? index === 2
                    ? "Control only"
                    : "Baseline only"
                  : row.gateExit === 1
                    ? "1 · BLOCK"
                    : "3 · Human review"}
              </strong>
            </div>
          </div>
        </section>
        <div className={ui.action}>
          <span>
            <GitCommitHorizontal aria-hidden="true" /> Commit{" "}
            <code title={row.revision}>{row.revision.slice(0, 12)}</code>
          </span>
          <button
            type="button"
            onClick={() => choose(index === 4 ? 1 : index + 1, true)}
          >
            {next}
            <ArrowRight aria-hidden="true" />
          </button>
        </div>
        <section className={ui.method}>
          <div>
            <span className={ui.kicker}>Boundary assertion</span>
            <h2>
              {index < 2 ? "What the suite missed" : "Generated JUnit test"}
            </h2>
            <p>{index < 2 ? current.gap : current.method}</p>
            {row.diagnostic?.findings[0] && (
              <p className={ui.diagnostic}>
                <b>Editor finding</b> {row.diagnostic.findings[0].message}
              </p>
            )}
            <p>
              {index === 1
                ? "A reviewer can hold the change for more evidence. The CLI returns BLOCK because the required test is missing."
                : "The CLI checks test names and JUnit outcomes. A passing report alone cannot prove an assertion ran or authorize a release."}
            </p>
          </div>
          <div className={ui.snippet}>
            <div>
              <FileCode2 aria-hidden="true" />{" "}
              {file.replace(".java", "Test.java")} ·{" "}
              {index < 2 ? "Missing check" : "Inserted method"}
            </div>
            <pre>
              <code>
                {index < 2
                  ? report.test
                  : report.generated.trimEnd().replace(/^    /gm, "")}
              </code>
            </pre>
            {index >= 2 && (
              <div>Method SHA-256 · {report.generatedSha256.slice(0, 16)}…</div>
            )}
          </div>
        </section>
        {scenario === 0 && index >= 2 && <Calendar />}
        <details className={ui.details}>
          <summary>Inspect revisions and rerun locally</summary>
          <p>
            This view reads saved evidence. The ZIP contains three Java
            projects. To repeat the experiments, run Maven locally.
          </p>
          <dl>
            {runs.map((r, i) => (
              <div key={r.id}>
                <dt>{stages[i][0]}</dt>
                <dd>
                  <span>Commit</span> <code>{r.revision}</code>
                  <br />
                  <span>Test source SHA-256</span>{" "}
                  <code>{r.testSourceSha256}</code>
                </dd>
              </div>
            ))}
          </dl>
          <p>
            From the configured project root with Java and Maven installed,
            reproduce all 30 builds and compare them with the saved evidence.
          </p>
          <pre>
            <code>.venv/bin/python -m scripts.regression129 --verify</code>
          </pre>
          <p>
            Use <code>--offline</code> after the dependencies have been cached.
            The command uses a temporary Git repository and leaves the current
            branch untouched.
          </p>
        </details>
        <Strength key={report.requirement} rebate={scenario === 1} />
        <Link className="rg-parcel14" href={"/challenge" + query + "#parcel"}>
          Investigate parcel pricing · What if code and test both changed?{" "}
          <ArrowRight aria-hidden="true" />
        </Link>
      </main>
    </>
  );
}
