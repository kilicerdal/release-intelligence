"use client";
import { Impact, Risks } from "./impact";
import { Evidence } from "./evidence";

import {
  Waypoints,
  FolderOpen,
  GitPullRequest,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  FileCode2,
  History,
  ClipboardPenLine,
  TriangleAlert,
  CircleCheck,
  FlaskConical,
  Monitor,
  Braces,
  X,
  Layers,
  FileDiff,
  ScanSearch,
  Clock3,
  Check,
  GitCommitHorizontal,
  ArrowRight,
} from "lucide-react";
import { type Test, type Tab, tabs } from "./assessment";
import { useAssessment } from "./use-assessment";
import { DecisionForm } from "./decision";
import { Verdict } from "./verdict";
import { Top, when as stamp, runQuery } from "./release";

export default function Home() {
  const {
    data,
    set,
    error,
    tab,
    go,
    panel,
    show,
    ref,
    file,
    pick,
    focus,
    select,
  } = useAssessment();
  if (error && !data)
    return (
      <>
        <Top queue />
        <main className="workspaceNotice">
          <section>
            <small>Release assessment</small>
            <h1>Evidence unavailable</h1>
            <p role="status">{error}</p>
            <div>
              <button onClick={() => location.reload()}>Retry this run</button>
              <a href="/reviews">
                Open review queue <ArrowRight />
              </a>
            </div>
          </section>
        </main>
      </>
    );
  if (!data)
    return (
      <main className="py-20" role="status">
        Loading release evidence…
      </main>
    );
  const d = data,
    gaps = d.rows.filter((r) => !r.covered),
    latest = d.history[0],
    passed = d.tests.filter((t) => t.status === "passed").length;
  const gh = d.github,
    num = gh?.number ?? d.custom?.number ?? 184;
  const canDecide = d.viewer.review && !d.archived && d.valid;
  const decision = (
    <button
      className="reviewDecision"
      disabled={!canDecide}
      onClick={() => show("decision")}
    >
      <ClipboardPenLine />
      {d.archived || !d.viewer.review
        ? "Read only"
        : !d.valid
          ? "Evidence incomplete"
          : "Record decision"}
    </button>
  );
  function openFile(n: string) {
    pick(n);
    move("files");
  }
  function impact(key: string) {
    select(key);
    move("map");
  }
  function files(names: string[]) {
    return (
      <div className="files">
        {names
          .filter((n) => d.artifacts?.some((a) => a.name === n))
          .map((n) => (
            <button
              className="outlineBtn"
              key={n}
              onClick={() => {
                pick(n);
                move("files");
              }}
            >
              <FolderOpen />
              {n}
            </button>
          ))}
      </div>
    );
  }
  const demo =
    !d.custom && d.valid && d.green && gaps.some((g) => g.key === "SET-104");
  function move(i: Tab) {
    go(i);
    show("");
  }
  const testRow = (t: Test) => (
    <button className="line" key={t.name} onClick={() => show(t)}>
      {t.status === "passed" ? (
        <CircleCheck className="good" />
      ) : (
        <TriangleAlert />
      )}
      <span className="grow text-left">{t.name}</span>
      <span>{t.duration.toFixed(2)}s</span>
      <ChevronRight />
    </button>
  );
  const code = (
    <>
      {!d.custom && (
        <p>
          The provider key now includes the attempt number. A second attempt can
          be treated as a new debit.
        </p>
      )}
      <pre>
        {d.diff.map((l, i) => (
          <span
            className={
              i > 1
                ? l.startsWith("+")
                  ? "add"
                  : l.startsWith("-")
                    ? "remove"
                    : ""
                : ""
            }
            key={i}
          >
            {l + "\n"}
          </span>
        ))}
      </pre>
    </>
  );
  return (
    <>
      <Top
        onTab={move}
        run={d.id}
        assessment={{
          github: !!gh,
          portal: !d.custom,
          workbench: d.projects.includes("recovery"),
          draftDecision: canDecide ? () => show("decision") : undefined,
        }}
      />
      <main>
        <div className="crumb">
          <BookOpen />
          {d.projects.length > 1 ? (
            <select
              className="projectPicker"
              aria-label="Project"
              value={d.project}
              onChange={(e) => location.assign("/?project=" + e.target.value)}
            >
              {d.projects.map((project) => (
                <option key={project}>{project}</option>
              ))}
            </select>
          ) : (
            d.project
          )}
          <span>/</span>
          {(gh?.repo ?? d.custom?.repo ?? "northstar/transactions")
            .split("/")
            .pop()}{" "}
          <ChevronRight /> Pull requests <ChevronRight />{" "}
          <strong>#{num}</strong>
        </div>
        <div className="title">
          <div>
            <h1>
              {gh?.title ?? d.custom?.title ?? "Retry settlement after timeout"}{" "}
              <span>#{num}</span>
            </h1>
            <div className="meta">
              <span className="branch">
                <GitPullRequest />
                {gh ? "Open at import" : "Open"}
              </span>
              <code>
                {gh?.branch ?? d.custom?.branch ?? "fix/settlement-retry"}
              </code>
              <ArrowRight />
              <code>{gh?.base ?? "main"}</code>
              <span
                className="commit"
                title={gh ? "GitHub head commit" : "Evidence fingerprint"}
              >
                <GitCommitHorizontal />
                {(gh?.head ?? d.revision).slice(0, 8)}
              </span>
            </div>
          </div>
          {tab !== "overview" && decision}
        </div>
        {d.archived && (
          <a className="mt-5" href={"/?run=" + d.current_run}>
            {d.probe ? "Diagnostic" : "Archived"} run #{d.id} · Return to
            candidate <ArrowRight />
          </a>
        )}
        <div className="riTools">
          {d.projects.includes("northstar") && (
            <a href={"/lab" + runQuery(d.id)}>
              <FlaskConical />
              Evidence lab <ArrowRight />
            </a>
          )}
          {!d.probe && (
            <a
              href={
                "/reviews?run=" +
                d.id +
                (d.project === "recovery" && num >= 9000
                  ? "&practice=true"
                  : "")
              }
            >
              <History />
              Review queue &amp; history
            </a>
          )}
          {d.projects.includes("recovery") &&
            (demo || d.probe || d.variant) && (
              <a href={"/workbench" + runQuery(d.id)}>
                <FlaskConical />
                Compare three versions <ArrowRight />
              </a>
            )}
          {d.assurance && (
            <small>
              {d.policy} · {d.variant ?? "JUnit 5"}
            </small>
          )}
        </div>
        <nav>
          {(Object.keys(tabs) as Tab[]).map((i) => {
            const [s, short] = tabs[i];
            const count = {
              overview: null,
              map: null,
              change: 1,
              tests: d.tests.length,
              log: d.history.length,
              files: d.artifacts?.length ?? 0,
            }[i];
            const Icon = {
              overview: Layers,
              map: Waypoints,
              change: FileDiff,
              tests: FlaskConical,
              log: History,
              files: FolderOpen,
            }[i];
            return (
              <button
                key={s}

                aria-current={i === tab ? "page" : undefined}
                onClick={() => go(i)}
              >
                <Icon />
                <span className="longTab">{s}</span>
                <span className="shortTab" aria-hidden="true">
                  {short}
                </span>{" "}
                {count !== null && <em>{count}</em>}
              </button>
            );
          })}
        </nav>
        {gh && (
          <div className="links mb-5">
            <a
              target="_blank"
              rel="noreferrer"
              href={`https://github.com/${gh.repo}/pull/${num}`}
            >
              View PR snapshot source <ArrowUpRight />
            </a>
            <a
              href={`https://github.com/${gh.repo}/actions/runs/${gh.run}/attempts/${gh.attempt}`}
              target="_blank"
              rel="noreferrer"
            >
              Workflow · {gh.conclusion}
              <ArrowUpRight />
            </a>
          </div>
        )}
        {tab === "map" && (
          <Impact
            d={d}
            focus={focus}
            onFocus={select}
            onTest={show}
            open={openFile}
            code={() => move("change")}
          />
        )}
        {tab === "files" && (
          <Evidence
            run={d.id}
            items={d.artifacts ?? []}
            selected={file}
            onSelect={pick}
          />
        )}
        {tab === "overview" && (
          <>
            <Verdict
              d={d}
              demo={demo}
              gaps={gaps}
              show={show}
              change={() => move("change")}
              impact={impact}
              decision={decision}
            />
            {d.provenance && (
              <section className="sourceNote">
                <strong>Java verification · {d.provenance.endpoint}</strong>
                <p>
                  {d.provenance.implementation} · Component{" "}
                  {d.provenance.component}
                </p>
                <details>
                  <summary>Test and configuration revisions</summary>
                  <p>Suite · {d.provenance.suite_revision}</p>
                  <p>
                    {d.provenance.configuration} ·{" "}
                    {d.provenance.configuration_revision}
                  </p>
                </details>
              </section>
            )}
            {d.failures.length > 0 && (
              <div className="mt-5">
                <Risks d={d} onTest={show} open={openFile} />
              </div>
            )}
            <div className="columns">
              <section>
                <div className="head">
                  <h3>Requirement coverage</h3>
                  <b>
                    {d.rows.length - gaps.length} of {d.rows.length} covered
                  </b>
                </div>
                <div className="bars">
                  {d.rows
                    .slice()
                    .reverse()
                    .map((r) => (
                      <i key={r.key} className={r.covered ? "fill" : ""} />
                    ))}
                </div>
                {d.rows.map((r) => (
                  <button
                    className="line requirement"
                    key={r.key}
                    onClick={() => show(r)}
                  >
                    <code>{r.key}</code>
                    <span className="grow text-left">{r.title}</span>
                    <span className={"pill " + (r.covered ? "green" : "gold")}>
                      {r.covered ? <CircleCheck /> : <TriangleAlert />}
                      {r.covered
                        ? "Covered"
                        : d.valid
                          ? r.level === "Failed"
                            ? "Failed"
                            : "Gap"
                          : "Unverified"}
                    </span>
                    <ChevronRight />
                  </button>
                ))}
              </section>
              <section>
                <div className="head">
                  <h3>
                    {d.probe
                      ? "Diagnostic checks"
                      : d.custom
                        ? "Project checks"
                        : "CI checks"}
                  </h3>
                  <span className={"pill " + (d.green ? "green" : "gold")}>
                    {d.green ? <Check /> : <TriangleAlert />}
                    {d.green ? "Passed" : "Check run"}
                  </span>
                </div>
                {["API", "Browser"]
                  .filter((group) => d.tests.some((t) => t.group === group))
                  .map((s, i) => {
                    const tests = d.tests.filter((t) => t.group === s);
                    return (
                      <button
                        key={s}
                        className="line groupRow"
                        onClick={() => show(s)}
                      >
                        {i ? <Monitor /> : <Braces />}
                        <span className="grow text-left">
                          {i ? "Browser journeys" : "API tests"}
                        </span>
                        <b>
                          {tests.filter((t) => t.status === "passed").length}/
                          {tests.length}
                        </b>
                        <ChevronRight />
                      </button>
                    );
                  })}
                <div className="run">
                  <Clock3 />
                  <select
                    aria-label="Evidence run"
                    value={d.id}
                    onChange={(e) => location.assign("/?run=" + e.target.value)}
                  >
                    {d.runs.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.probe ? "Probe" : "Run"} #{r.id} · {stamp(r.created)}
                      </option>
                    ))}
                  </select>
                </div>
                <button className="plain" onClick={() => go("tests")}>
                  View test results <ArrowRight />
                </button>
              </section>
            </div>
            {!d.failures.length && d.findings.length > 0 && (
              <Risks d={d} onTest={show} open={openFile} />
            )}
            {demo && d.suggestion && (
              <section className="action mb-5">
                <ScanSearch />
                <div>
                  <h3>AI test recommendation</h3>
                  <p>
                    {d.suggestion.summary} {d.suggestion.text}
                  </p>
                  <div className="links">
                    <a
                      onClick={(e) => {
                        e.preventDefault();
                        show(d.rows.find((r) => r.key === "SET-104")!);
                      }}
                      href={`/?run=${d.id}#SET-104`}
                    >
                      SET-104 <ArrowUpRight />
                    </a>
                    <a
                      onClick={(e) => {
                        e.preventDefault();
                        move("change");
                      }}
                      href={`/?run=${d.id}#change`}
                    >
                      settlement.py <ArrowUpRight />
                    </a>
                    {d.telemetry && (
                      <button onClick={() => openFile("assessment.json")}>
                        View supporting checks <ArrowRight />
                      </button>
                    )}
                    <span className="text-xs text-slate-600">
                      Local · {d.suggestion.model} · {d.suggestion.seconds}s
                    </span>
                  </div>
                </div>
                <button className="outlineBtn" onClick={() => show("steps")}>
                  Review steps
                  <ArrowRight />
                </button>
              </section>
            )}
            <section className="action">
              <ScanSearch />
              <div>
                <h3>
                  {latest
                    ? "Latest decision · " + latest.outcome
                    : d.archived
                      ? "Read-only snapshot"
                      : "Human review pending"}
                </h3>
                <p>
                  {latest
                    ? latest.rationale
                    : d.archived
                      ? "Decisions are recorded against the latest candidate."
                      : demo
                        ? d.suggestion
                          ? "Only a reviewer can approve or hold this release."
                          : "Simulate a timeout after the debit, retry the payment, then verify the final balance."
                        : "Review the evidence and record a decision."}
                </p>
              </div>
              <button
                className="outlineBtn"
                disabled={!latest && !canDecide && !d.archived}
                onClick={() =>
                  latest || d.archived
                    ? go("log")
                    : show(d.suggestion || !demo ? "decision" : "steps")
                }
              >
                {latest || d.archived
                  ? "View log"
                  : d.suggestion || !demo
                    ? "Decide"
                    : "Review steps"}
                <ArrowRight />
              </button>
            </section>
          </>
        )}
        {tab === "change" && (
          <section className="detail">
            <h3>
              <FileCode2 />
              {d.file}
            </h3>
            {code}
            {files(["settlement.diff", "component.diff", "changes.json"])}
            <button className="plain" onClick={() => show(d.rows[0])}>
              Inspect {d.rows[0].key} <ArrowRight />
            </button>
          </section>
        )}
        {tab === "tests" && (
          <section>
            <div className="head">
              <h3>
                Run #{d.id} · {gh ? "GitHub checks" : "Local checks"}
              </h3>
              <b>
                {passed}/{d.tests.length} passed
              </b>
            </div>
            {d.tests.map(testRow)}
          </section>
        )}
        {tab === "log" && (
          <section className="detail">
            <h3>Decision log · Run #{d.id}</h3>
            {!latest && <p>No decisions recorded for this run.</p>}
            {d.history.map((h) => (
              <article key={h.id}>
                <small>
                  {stamp(h.created)} · {h.assessment}
                </small>
                <h3>
                  {h.outcome} · {h.reviewer}
                </h3>
                <p>{h.rationale}</p>
                {h.context?.policy && (
                  <div className="audit">
                    <b>
                      {h.context.override ? "Risk override" : "Review"} ·{" "}
                      {h.context.verified_user
                        ? "Authenticated"
                        : "Local identity"}{" "}
                      · #{h.id}
                    </b>
                    <p>
                      {h.context.followup &&
                        "Follow-up · " + h.context.followup}
                    </p>
                    <span>
                      {h.context.policy} ·{" "}
                      {h.context.findings.join(", ") || "No open findings"} ·
                      Previous entry {h.context.previous || "none"}
                    </span>
                    {h.context.manifest && (
                      <code>Manifest · {h.context.manifest}</code>
                    )}
                  </div>
                )}
              </article>
            ))}
          </section>
        )}
        {d.telemetry && (
          <div className="traceBar">
            <button
              className="plain"
              onClick={() => openFile("telemetry.json")}
            >
              Analysis trace · {d.telemetry.id.slice(0, 10)} · {d.telemetry.ms}{" "}
              ms <ArrowUpRight />
            </button>
            <button
              className="plain"
              onClick={() => openFile("assessment.json")}
            >
              Assessment JSON <FileCode2 />
            </button>
          </div>
        )}
        <footer>
          Know what changed. Know what was tested. Know what risk remains.
        </footer>
      </main>
      <dialog
        ref={ref}
        aria-labelledby="heading"
        onCancel={() => show("")}
        onClick={(e) => {
          if (e.target === ref.current) show("");
        }}
      >
        <div className="modal">
          <button className="close" aria-label="Close" onClick={() => show("")}>
            <X />
          </button>
          {typeof panel === "object" ? (
            "rule" in panel ? (
              <>
                <small>
                  {panel.key} · {panel.severity} priority
                </small>
                <h2 id="heading">{panel.title}</h2>
                <p>{panel.rule}</p>
                {files([
                  "requirements.json",
                  "settlement.diff",
                  "component.diff",
                ])}
                <h3>{panel.journey}</h3>
                <code>{panel.api}</code>
                <h3>Mapped tests · {panel.level}</h3>
                {panel.links.length ? (
                  panel.links.map((name) => {
                    const t = d.tests.find((t) => t.name === name);
                    return t ? (
                      testRow(t)
                    ) : (
                      <p key={name}>Missing result · {name}</p>
                    );
                  })
                ) : (
                  <p>
                    No test covers this requirement.{" "}
                    {panel.key === "SET-104" &&
                      !d.custom &&
                      "SET-103 only checks retries after confirmation."}
                  </p>
                )}
                <div className="links">
                  <button onClick={() => impact(panel.key)}>
                    Trace coverage <Waypoints />
                  </button>
                  <button onClick={() => move("change")}>
                    Inspect change <ArrowRight />
                  </button>
                  {!d.custom && panel.key === "SET-104" && !panel.covered && (
                    <button onClick={() => show("steps")}>
                      Review steps <ArrowRight />
                    </button>
                  )}
                </div>
              </>
            ) : (
              <>
                <small>
                  {panel.group} · {panel.status}
                </small>
                <h2 id="heading">{panel.name}</h2>
                {panel.proof && (
                  <>
                    <h3>Business assertions · {panel.proof.origin}</h3>
                    <p>{panel.proof.source}</p>
                    {panel.assertions?.map((a) => (
                      <div className="statLine" key={a.field}>
                        <b>
                          {a.field} · {a.passed ? "Pass" : "Fail"}
                        </b>
                        <span>
                          Expected {a.expected} · Observed {a.actual}
                        </span>
                      </div>
                    ))}
                    {!!panel.missing?.length && (
                      <p>Missing · {panel.missing.join(", ")}</p>
                    )}
                  </>
                )}
                {panel.calls?.length ? (
                  <>
                    <h3>Observed requests</h3>
                    {panel.calls.map((c, i) => (
                      <div className="call" key={i}>
                        <code>
                          {c.route}
                          {c.timeout ? "?timeout=true" : ""}
                        </code>
                        <b>{c.status}</b>
                        {c.lines.length > 0 && (
                          <p>
                            Settlement lines ·{" "}
                            {c.lines.map((n) => (
                              <span
                                className={d.changed?.includes(n) ? "hit" : ""}
                                key={n}
                              >
                                {n}{" "}
                              </span>
                            ))}
                          </p>
                        )}
                      </div>
                    ))}
                  </>
                ) : null}
                <h3>JUnit evidence</h3>
                <pre>{panel.raw}</pre>
                {files(panel.artifacts ?? [])}
              </>
            )
          ) : panel === "decision" ? (
            <DecisionForm
              d={d}
              num={num}
              onSaved={(report) => {
                set(report);
                move("log");
              }}
            />
          ) : panel === "steps" ? (
            <>
              <small>Critical · SET-104</small>
              {d.suggestion && (
                <>
                  <p>
                    Local AI selected this scenario from four reviewed tests.
                    The cited change is
                  </p>
                  <pre>{d.suggestion.choice.added_line}</pre>
                </>
              )}
              <h2 id="heading">Check for a duplicate debit</h2>
              <ol>
                <li>Open a fresh $1,000 sandbox account.</li>
                <li>Create a $25 payment and select Simulate timeout.</li>
                <li>
                  Retry once. Expect $975. A balance of $950 means a second
                  debit occurred.
                </li>
              </ol>
              <a href="/portal" target="_blank" rel="noreferrer">
                Open account portal <ArrowUpRight />
              </a>
            </>
          ) : (
            <>
              <h2 id="heading">{panel} checks</h2>
              {d.tests.filter((t) => t.group === panel).map(testRow)}
            </>
          )}
        </div>
      </dialog>
    </>
  );
}
