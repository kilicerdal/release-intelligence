"use client";
import { useState, useEffect } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Download,
  GitPullRequest,
  History,
  Plus,
} from "lucide-react";
import {
  Top,
  request,
  useReport,
  Waiting,
  when,
  usePageTitle,
} from "../release";
type Decision = {
  id: number;
  analysis: number;
  outcome: string;
  rationale: string;
  reviewer: string;
  created: string;
  context: {
    due?: string;
    owner?: string;
    requirement?: string;
    followup?: string;
    override?: boolean;
  };
};
type Summary = {
  id: number;
  scope: string[];
  variant?: string;
  head: string;
  title: string;
  status: string;
  valid: boolean;
  archived: boolean;
  critical: string[];
  issues: string[];
  created: string;
  total: number;
  passed: number;
  workflow?: number;
  attempt: number;
  collector: string;
  tested: string;
  base?: string;
  policy: string;
  provenance?: {
    endpoint: string;
    implementation: string;
    component: string;
    suite_revision: string;
    configuration: string;
    configuration_revision: string;
  };
  history: Decision[];
  followup?: Decision;
};
type Review = {
  current: Summary;
  since?: Summary;
  changes: Record<string, string[]>;
  timeline: Summary[];
  checks: {
    name: string;
    summary: string;
    events: {
      run: number;
      status: string;
      environment: string;
      created: string;
      revision: string;
      artifacts: string[];
      signal: string;
      origin?: string;
    }[];
  }[];
  followup?: Decision;
  review: boolean;
};

type QueuePage = {
  items: Summary[];
  page: number;
  size: number;
  total: number;
  practice_available: boolean;
  can_practice: boolean;
};
const filters = [
  "All",
  "Critical",
  "On hold",
  "Pending",
  "Stale or incomplete",
];
const initial = { q: "", filter: "All", practice: false, page: 1, run: 0 };
function paramsFor({ q, filter, practice, page, run }: typeof initial) {
  const params = new URLSearchParams({
    page: String(page),
    size: "10",
    filter,
    practice: String(practice),
  });
  if (q) params.set("q", q);
  if (run) params.set("run", String(run));
  return params.toString();
}
function positive(value: string | null) {
  const id = Number(value);
  return Number.isSafeInteger(id) && id > 0 ? id : 0;
}
export default function Queue() {
  const [criteria, setCriteria] = useState(initial);
  const [ready, activate] = useState(false);
  const [phrase, search] = useState("");
  const [busy, wait] = useState(false),
    [problem, warn] = useState("");
  const { filter, practice: trainingOnly, page, run } = criteria;
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const q = params.get("q")?.slice(0, 80) ?? "";
    search(q);
    setCriteria({
      q,
      page: positive(params.get("page")) || 1,
      filter: filters.find((f) => f === params.get("filter")) ?? "All",
      run: positive(params.get("run")),
      practice: params.get("practice") === "true",
    });
    activate(true);
  }, []);
  useEffect(() => {
    if (phrase === criteria.q) return;
    const id = setTimeout(
      () => setCriteria((old) => ({ ...old, q: phrase, run: 0, page: 1 })),
      180,
    );
    return () => clearTimeout(id);
  }, [phrase, criteria.q]);
  useEffect(() => {
    if (ready)
      history.replaceState(
        null,
        "",
        "/reviews?" + paramsFor(criteria) + (run ? location.hash : ""),
      );
  }, [criteria, ready]);
  function update(value: Partial<typeof initial>) {
    setCriteria((old) => ({ ...old, run: 0, page: 1, ...value }));
  }
  const {
    data: response,
    error,
    reload,
  } = useReport<QueuePage>(
    ready ? "reviews?" + paramsFor({ ...criteria, run: 0 }) : "",
  );
  // A result from the previous search still has the old query in its link.
  const pageData = phrase === criteria.q ? response : undefined;
  const visible = pageData?.items;
  const id = run || visible?.[0]?.id;
  const detail = useReport<Review>(id ? "reviews/" + id : "");
  const data = detail.data,
    c = data?.current;
  useEffect(() => {
    if (c && location.hash === "#selected") {
      const target = document.getElementById("selected");
      target?.focus({ preventScroll: true });
      if (matchMedia("(max-width:790px)").matches)
        target?.scrollIntoView({ block: "start" });
    }
  }, [c]);
  usePageTitle(
    c
      ? c.scope[0] + " · PR #" + c.scope[3] + " · Review queue"
      : "Review queue",
  );
  async function practice(previous = 0) {
    wait(true);
    warn("");
    try {
      const d = await request<{ id: number }>("practice", { previous });
      location.assign(
        "/reviews?" + paramsFor({ ...initial, practice: true, run: d.id }),
      );
    } catch (e) {
      warn((e as Error).message);
      wait(false);
    }
  }
  const training = c?.scope[0] === "recovery" && Number(c.scope[3]) >= 9000;
  return (
    <>
      <Top queue run={id ?? 0} />
      <main className="lab">
        <div className="labHead">
          <div>
            <small>Release governance · Local history</small>
            <h1>Review queue</h1>
          </div>
          {pageData?.can_practice && (
            <button disabled={busy} onClick={() => practice()}>
              <Plus />
              New practice PR
            </button>
          )}
        </div>
        {problem && <p role="alert">{problem}</p>}
        <div className="labGrid">
          <section className="queueBox">
            <div className="queueControls" aria-busy={!ready}>
              <div
                className="queueToggle"
                role="group"
                aria-label="Review source"
              >
                <button
                  disabled={!ready}
                  aria-pressed={!trainingOnly}
                  onClick={() => update({ practice: false })}
                >
                  Releases
                </button>
                <button
                  disabled={!ready}
                  aria-pressed={trainingOnly}
                  onClick={() => update({ practice: true })}
                >
                  Practice
                </button>
              </div>
              <input
                maxLength={80}
                type="search"
                disabled={!ready}
                aria-label="Search reviews"
                value={phrase}
                placeholder="PR, project, owner or date"
                onChange={(e) => search(e.target.value)}
              />
              <select
                disabled={!ready}
                aria-label="Filter queue"
                value={filter}
                onChange={(e) => update({ filter: e.target.value })}
              >
                {filters.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
              <p role="status" className="queueCount">
                {pageData
                  ? pageData.total +
                    " " +
                    (trainingOnly ? "practice " : "") +
                    (pageData.total === 1 ? "review" : "reviews")
                  : "Looking up reviews…"}
              </p>
            </div>
            {!visible || error ? (
              <Waiting message={error} retry={reload} />
            ) : (
              visible.length === 0 && (
                <p>
                  No reviews match.{" "}
                  <button
                    onClick={() => {
                      search("");
                      update({ filter: "All", q: "", practice: false });
                    }}
                  >
                    Clear filters
                  </button>
                </p>
              )
            )}
            {visible?.map((r) => (
              <a
                href={
                  "/reviews?" +
                  paramsFor({ ...criteria, run: r.id }) +
                  "#selected"
                }
                key={r.id}
                aria-current={id === r.id ? "true" : undefined}
              >
                <small>
                  {r.scope[0]} / #{r.scope[3]}
                </small>
                <b>{r.title}</b>
                <span>
                  {r.status} · {r.history[0]?.outcome ?? "Pending"}
                </span>
                {r.followup?.analysis === r.id && r.followup?.context.owner && (
                  <span>
                    {r.followup.context.owner} · {r.followup.context.due}
                  </span>
                )}
              </a>
            ))}
            {pageData && pageData.total > pageData.size && (
              <div className="queuePages">
                <button
                  className="outlineBtn"
                  disabled={page <= 1}
                  onClick={() => update({ page: page - 1 })}
                >
                  Previous
                </button>
                <span aria-live="polite">
                  {page} / {Math.ceil(pageData.total / pageData.size)}
                </span>
                <button
                  className="outlineBtn"
                  disabled={page * pageData.size >= pageData.total}
                  onClick={() => update({ page: page + 1 })}
                >
                  Next
                </button>
              </div>
            )}
          </section>
          {!id && pageData ? (
            <div className="labBox">
              <h2>{trainingOnly ? "Practice reviews" : "Release reviews"}</h2>
              <p>
                {trainingOnly && !pageData.practice_available
                  ? "Start a practice PR to rehearse a decision without changing release history."
                  : "Try another project, filter or search term."}
              </p>
            </div>
          ) : !c || !data || detail.error ? (
            <Waiting message={detail.error} retry={detail.reload} />
          ) : (
            <div className="stackLab" id="selected" tabIndex={-1}>
              <section className="labBox">
                <small>
                  {c.scope[2]} / #{c.scope[3]} ·{" "}
                  {c.archived ? "Archived" : "Current"} snapshot
                </small>
                <h2>{c.title}</h2>
                <div className="statLine">
                  <b
                    className={c.status === "Ready" ? "passLabel" : "warnText"}
                  >
                    {c.status}
                  </b>
                  <span>
                    {c.passed}/{c.total} passed · Policy {c.policy}
                  </span>
                </div>
                {c.issues.map((n) => (
                  <p key={n}>{n}</p>
                ))}
                <p>
                  {c.critical.length
                    ? "Open critical requirements · " + c.critical.join(", ")
                    : "No open critical requirements in scope"}
                </p>
                <div className="labActions">
                  <a className="solidButton" href={"/?run=" + c.id}>
                    {data.review && c.valid && !c.archived
                      ? "Review and decide"
                      : "View assessment"}{" "}
                    <ArrowRight />
                  </a>
                  <a href={"/api/reviews/" + c.id + "/export"} download>
                    <Download />
                    Private report
                  </a>
                </div>
                <details>
                  <summary>Revision and evidence</summary>
                  {c.provenance && (
                    <>
                      <p>
                        Implementation · {c.provenance.implementation} (
                        {c.provenance.endpoint})
                      </p>
                      <p>Component · {c.provenance.component}</p>
                      <p>Suite · {c.provenance.suite_revision}</p>
                      <p>
                        {c.provenance.configuration} ·{" "}
                        {c.provenance.configuration_revision}
                      </p>
                    </>
                  )}
                  <p>Head · {c.head}</p>
                  <p>Tested · {c.tested}</p>
                  {c.base && <p>Base · {c.base}</p>}
                  <p>
                    {c.collector} ·{" "}
                    {c.workflow
                      ? "Workflow " + c.workflow + " · Attempt " + c.attempt
                      : "Run " + c.id}{" "}
                    · {when(c.created)}
                  </p>
                  <a href={"/?run=" + c.id + "#files/manifest.json"}>
                    Inspect manifest <ArrowUpRight />
                  </a>
                </details>
              </section>
              {training && (
                <section className="labBox practice">
                  <h3>
                    <GitPullRequest />
                    Practice review · {c.variant}
                  </h3>
                  <p>
                    Record a hold on the original version, inspect the partial
                    repair, then reassess the complete repair. Each revision
                    needs a new decision.
                  </p>
                  {data.review && !c.archived && c.variant !== "repaired" && (
                    <button disabled={busy} onClick={() => practice(c.id)}>
                      Run {c.variant === "original" ? "partial" : "complete"}{" "}
                      repair <ArrowRight />
                    </button>
                  )}
                </section>
              )}
              {data.followup && (
                <section className="labBox">
                  <h3>
                    {data.followup.analysis === c.id
                      ? "Latest decision"
                      : "Previous decision"}{" "}
                    · {data.followup.outcome}
                  </h3>
                  <p>
                    {data.followup.reviewer} · {when(data.followup.created)}
                  </p>
                  <b>{data.followup.rationale}</b>
                  {data.followup.context.followup && (
                    <p>
                      {[
                        data.followup.context.requirement,
                        data.followup.context.owner,
                        data.followup.context.due,
                        data.followup.context.followup,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  )}
                  {data.followup.analysis !== c.id && (
                    <p>Prior decisions do not carry forward.</p>
                  )}
                </section>
              )}
              {data.since && (
                <section className="labBox">
                  <h3>Changes since run #{data.since.id}</h3>
                  {Object.entries(data.changes).map(([k, v]) => (
                    <div key={k} className="statLine">
                      <span>{k}</span>
                      <b>{v.join(", ") || "—"}</b>
                    </div>
                  ))}
                </section>
              )}
              {data.checks.length > 0 && (
                <section className="labBox">
                  <h3>Failure history</h3>
                  <p>
                    Compare the same test across runs. A later pass leaves
                    earlier evidence intact.
                  </p>
                  {data.checks.map((t) => (
                    <details key={t.name}>
                      <summary>
                        {t.name} · {t.summary}
                      </summary>
                      {t.events.map((e) => (
                        <div key={e.run} className="statLine">
                          <div>
                            <b>
                              #{e.run} · {e.status} · {e.revision.slice(0, 9)}
                            </b>
                            <p>
                              {e.environment} · {when(e.created)}
                            </p>
                            {e.signal && (
                              <p>
                                {e.origin ? e.origin + " · " : ""}
                                {e.signal}
                              </p>
                            )}
                          </div>
                          {e.artifacts.map((a) => (
                            <a
                              key={a}
                              href={
                                "/?run=" +
                                e.run +
                                "#files/" +
                                encodeURIComponent(a)
                              }
                            >
                              {a}
                              <ArrowUpRight />
                            </a>
                          ))}
                        </div>
                      ))}
                    </details>
                  ))}
                </section>
              )}
              <section className="labBox">
                <h3>
                  <History />
                  Revision history
                </h3>
                {data.timeline.map((t) => (
                  <div key={t.id} className="statLine">
                    <div>
                      <a href={"/?run=" + t.id}>
                        #{t.id} · {t.variant ?? t.head.slice(0, 9)}{" "}
                        <ArrowUpRight />
                      </a>
                      <p>
                        {t.status} · {when(t.created)}
                      </p>
                    </div>
                    <a href={"/?run=" + t.id + "#log"}>
                      {t.history[0]?.outcome ?? "No decision"}
                    </a>
                  </div>
                ))}
                <p>
                  Up to eight revisions through the selected snapshot. Reports
                  include reviewer details and are for private use.
                </p>
              </section>
            </div>
          )}
        </div>
      </main>
    </>
  );
}
