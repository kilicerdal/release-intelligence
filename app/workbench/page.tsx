"use client";
import { usePageTitle } from "../release";
import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  Check,
  ChevronRight,
  Download,
  FileCheck2,
  FlaskConical,
  GitBranch,
  ListChecks,
  RotateCcw,
  ScanSearch,
  Timer,
  X,
} from "lucide-react";
import { request, Top, usd, useReport, Waiting, when } from "../release";
import { Analysis } from "./study";

type TestRow = {
  name: string;
  requirement: string;
  status: string;
  duration: number;
  expectedCalls: [boolean, number][];
  proof: {
    amount: number;
    balance: number;
    debits: number;
    state: string;
    source: string;
    scenario: string;
    calls: { status: number; timeout: boolean; payment: number }[];
  };
  assertions: {
    field: string;
    expected: string | number;
    actual: string | number;
    passed: boolean;
  }[];
  reruns: {
    id: number;
    requested_by: string;
    created: string;
    elapsed_ms: number;
    outcome: { status: string };
  }[];
  investigation?: {
    category: string;
    reason: string;
    groups: { signal: string }[];
  };
};
type Panel = {
  id: number;
  variant: string;
  head: string;
  passed: number;
  total: number;
  tests: TestRow[];
  ingest: number;
  telemetry: { ms: number };
};
type Lab = {
  panels: Panel[];
  review: boolean;
  user: string | null;
  weak: { missing: string[]; status: string; supported: boolean };
  boundary_control: string;
};
const names = ["Original", "Stable key", "Repaired"];
const scenarios: Record<string, string> = {
  timeout: "Lost confirmation",
  high: "High-value retry",
  repeat: "Two timeouts",
  replay: "Confirmed replay",
  exact: "Exact balance",
  funds: "Over balance",
  normal: "First payment",
};
const tabs = ["Compare", "Impact", "Test planner", "AI study"];
const icons = [FlaskConical, GitBranch, Timer, ScanSearch];

export default function Workbench() {
  usePageTitle("Settlement workbench");
  const { data, error, reload } = useReport<Lab>("comparison");
  const [tab, open] = useState(0),
    [index, pick] = useState(0);
  useEffect(() => {
    const sync = () => {
      const [section, id] = location.hash.slice(1).split("/");
      open(
        Math.max(
          0,
          tabs.map((s) => s.toLowerCase().replace(" ", "-")).indexOf(section),
        ),
      );
      if (data) {
        const i = data.panels[0].tests.findIndex((t) => t.name === id);
        pick(Math.max(i, 0));
      }
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, [data]);
  return (
    <>
      <Top />
      <main className="lab">
        <div className="labHead">
          <div>
            <small>Northstar / Settlement · PR #185</small>
            <h1>Release workbench</h1>
          </div>
          <a
            className="softButton"
            href="/api/comparison?download=true"
            download
          >
            <Download />
            Export evidence
          </a>
        </div>
        <div className="labTabs" role="navigation" aria-label="Analysis views">
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <a
                key={t}
                aria-current={i === tab ? "page" : undefined}
                href={"#" + t.toLowerCase().replace(" ", "-")}
              >
                <Icon />
                {t}
              </a>
            );
          })}
        </div>
        {!data || error ? (
          <Waiting message={error} retry={reload} />
        ) : tab === 0 ? (
          <Compare lab={data} index={index} reload={reload} />
        ) : tab === 1 ? (
          <Impact />
        ) : tab === 2 ? (
          <Planner run={data.panels[0].id} />
        ) : (
          <Analysis />
        )}
        <div className="labFoot">
          Synthetic evidence · Local analysis · A reviewer makes the release
          decision.
        </div>
      </main>
    </>
  );
}
function Compare({
  lab,
  index,
  reload,
}: {
  lab: Lab;
  index: number;
  reload: () => void;
}) {
  const { panels } = lab;
  const tests = panels.map((p) => p.tests[index]),
    focus = tests[0],
    success = tests[2];
  const double = focus.proof.debits > success.proof.debits;
  const title = double
    ? "A retry posted " +
      (focus.proof.debits === 2 ? "two" : "three") +
      " debits."
    : focus.status === "failure"
      ? "The money moved. The payment stayed open."
      : "All three versions agree.";
  const desc = double
    ? "A key tied to each attempt treated the same payment as a new debit."
    : focus.status === "failure"
      ? "Both earlier versions checked the remaining funds before recognizing the committed debit."
      : "A useful control. This case alone cannot distinguish the two repairs.";
  return (
    <>
      <div className="labHero">
        <div>
          <small>API replay · $1,000 opening balance</small>
          <h2>Which fix holds up?</h2>
          <p>Compare the same ten scenarios across three revisions.</p>
        </div>
        <div className="passStrip">
          {panels.map((p, i) => (
            <a
              key={p.id}
              href={"/?run=" + p.id + "#tests"}
              aria-description="Passed tests out of total"
            >
              <span>
                {names[i]} <ArrowUpRight />
              </span>
              <b>
                {p.passed}
                <em> / {p.total}</em>
              </b>
              <div>
                {p.tests.map((t) => (
                  <i key={t.name} className={t.status} />
                ))}
              </div>
            </a>
          ))}
        </div>
      </div>
      <div className="labGrid">
        <section className="casesLab">
          <h3>
            Scenarios <span>10</span>
          </h3>
          {panels[0].tests.map((t, i) => (
            <a
              key={t.name}
              href={"#compare/" + t.name}
              aria-current={i === index ? "true" : undefined}
            >
              <span>
                <strong>{usd(t.proof.amount)}</strong>
                {scenarios[t.proof.scenario]}
              </span>
              <span className="dotsLab">
                {panels.map((p, j) => {
                  const ok = p.tests[i].status === "passed";
                  return (
                    <span
                      key={p.id}
                      title={names[j] + (ok ? " passed" : " failed")}
                      className={ok ? "passMark" : "failMark"}
                    >
                      {ok ? <Check /> : <X />}
                    </span>
                  );
                })}
              </span>
            </a>
          ))}
        </section>
        <div className="stackLab">
          <section aria-live="polite" className="proofPanel">
            <small>
              {focus.requirement} · {scenarios[focus.proof.scenario]} ·{" "}
              {usd(focus.proof.amount)}
            </small>
            <h2>{title}</h2>
            <p>{desc}</p>
            <div
              className="proofMatrix"
              role="table"
              aria-label="Settlement outcomes"
            >
              <div role="row">
                <span role="columnheader">Outcome</span>
                {panels.map((p, i) => (
                  <span key={p.id} role="columnheader">
                    <a title={p.head} href={"/?run=" + p.id + "#change"}>
                      {names[i]}
                      <ArrowUpRight />
                    </a>
                  </span>
                ))}
              </div>
              <div role="row">
                <span role="rowheader">HTTP</span>
                {tests.map((t, i) => (
                  <span
                    key={i}
                    role="cell"
                    className={
                      t.proof.calls.map((c) => c.status).join() !=
                      t.expectedCalls.map((c) => c[1]).join()
                        ? "mismatch"
                        : ""
                    }
                  >
                    {t.proof.calls.map((c) => c.status).join(" → ")}
                  </span>
                ))}
              </div>
              {["balance", "debits", "state"].map((field) => (
                <div key={field} role="row">
                  <span role="rowheader">
                    {field === "balance"
                      ? "Balance"
                      : field === "debits"
                        ? "Debits"
                        : "Payment"}
                  </span>
                  {tests.map((t, i) => {
                    const a = t.assertions.find((a) => a.field === field)!;
                    return (
                      <span
                        key={i}
                        role="cell"
                        className={a.passed ? "" : "mismatch"}
                      >
                        {field === "balance" ? usd(Number(a.actual)) : a.actual}
                        {!a.passed && (
                          <span className="sr-only"> (failed)</span>
                        )}
                      </span>
                    );
                  })}
                </div>
              ))}
              <div role="row">
                <span role="rowheader">Proof</span>
                {panels.map((p, i) => (
                  <span key={p.id} role="cell">
                    <a
                      href={"/?run=" + p.id + "#files/assertions.json"}
                      className={
                        tests[i].status === "passed" ? "passLabel" : "failLabel"
                      }
                    >
                      {tests[i].status === "passed" ? "Pass" : "Fail"}{" "}
                      <ArrowUpRight />
                    </a>
                  </span>
                ))}
              </div>
            </div>
            <div className="expected">
              <FileCheck2 />
              <div>
                <b>
                  Expected after{" "}
                  {success.proof.calls.length > 1
                    ? "the last request"
                    : "one request"}
                </b>
                <p>
                  {success.assertions
                    .map((a) =>
                      a.field === "balance"
                        ? usd(Number(a.expected)) + " remaining"
                        : a.field === "debits"
                          ? a.expected +
                            " debit" +
                            (a.expected === 1 ? "" : "s")
                          : String(a.expected),
                    )
                    .join(" · ")}{" "}
                  · Same payment ID
                </p>
              </div>
            </div>
          </section>
          {focus.status === "failure" && (
            <Investigation
              lab={lab}
              key={focus.name}
              index={index}
              reload={reload}
            />
          )}
          <section className="labBox">
            <h3>
              <ListChecks />
              Would a weaker test catch this?
            </h3>
            <p>
              In the $25 repaired case, removing the{" "}
              {lab.weak.missing.join(", ")} assertion leaves a{" "}
              {lab.weak.status === "passed" ? "passing" : "failing"} test.
              Direct support is {lab.weak.supported ? "present" : "withheld"}. A
              separate strict funds check{" "}
              {lab.boundary_control === "failure" ? "fails" : "passes"} the
              exact-balance control.
            </p>
            <details>
              <summary>Source and runtime</summary>
              {panels.map((p, i) => (
                <div key={p.id} className="statLine">
                  <span>
                    {names[i]} · {p.head.slice(0, 9)}
                  </span>
                  <span>
                    {p.ingest} ms suite · {p.telemetry.ms} ms policy
                  </span>
                </div>
              ))}
              <p>
                {focus.proof.source} · {focus.name}
              </p>
            </details>
          </section>
          <div className="labActions">
            <a href="/portal">
              Try the account portal <ArrowUpRight />
            </a>
            <a href={"/reviews?run=" + panels[2].id}>
              Review the repair <ChevronRight />
            </a>
          </div>
        </div>
      </div>
    </>
  );
}
function Investigation({
  lab,
  index,
  reload,
}: {
  lab: Lab;
  index: number;
  reload: () => void;
}) {
  const [version, set] = useState(0),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  const p = lab.panels[version],
    t = p.tests[index];
  return (
    <section className="labBox">
      <h3>
        <ScanSearch />
        Failure investigation
      </h3>
      {lab.panels[1].tests[index].status === "failure" && (
        <select
          aria-label="Failed version"
          value={version}
          onChange={(e) => set(Number(e.target.value))}
        >
          <option value={0}>Original</option>
          <option value={1}>Stable key</option>
        </select>
      )}
      <b>Likely cause · {t.investigation?.category}</b>
      <p>{t.investigation?.reason}</p>
      <p>
        Mismatch in {t.investigation?.groups[0].signal} · {t.proof.source}
      </p>
      {t.reruns.map((r) => (
        <div key={r.id} className="statLine">
          <span>
            {r.requested_by} · {when(r.created)}
          </span>
          <b>
            Retry · {r.outcome.status} · {r.elapsed_ms} ms
          </b>
        </div>
      ))}
      {lab.review && t.reruns.length < 3 ? (
        <form
          className="labForm"
          onSubmit={async (e) => {
            e.preventDefault();
            const reviewer = new FormData(e.currentTarget).get("reviewer");
            warn("");
            wait(true);
            try {
              await request("reviews/" + p.id + "/rerun", {
                reviewer,
                test: t.name,
              });
              reload();
            } catch (err) {
              warn((err as Error).message);
            } finally {
              wait(false);
            }
          }}
        >
          <label>
            Reviewer
            <input
              name="reviewer"
              readOnly={!!lab.user}
              defaultValue={lab.user ?? ""}
              minLength={2}
              maxLength={80}
              required
              placeholder="Your name"
            />
          </label>
          <button disabled={busy}>
            <RotateCcw />
            Repeat diagnostic
          </button>
        </form>
      ) : (
        <p>{lab.review ? "Three reruns recorded." : "Read-only review"}</p>
      )}
      <p role="status">
        {error ||
          "Replays the local suite and saves this check separately. The candidate remains unchanged."}
      </p>
    </section>
  );
}

type Route = {
  tests: string[];
  path: string;
  chain: string[];
  owner: string;
  api: string;
  requirement: string;
  journey: string;
  basis: string;
};
type Graph = {
  affected: string[];
  excluded: string[];
  unknown: string[];
  docs: string[];
  routes: Route[];
};
function Impact() {
  const [paths, change] = useState("shared/amount.py\nbank/settlement.py"),
    [graph, set] = useState<Graph>(),
    [err, warn] = useState("");
  useEffect(() => {
    let active = true;
    set(undefined);
    warn("");
    const list = paths
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    if (list.length)
      request<Graph>("impact", { paths: list })
        .then((g) => {
          if (active) set(g);
        })
        .catch((e) => {
          if (active) warn(e.message);
        });
    return () => {
      active = false;
    };
  }, [paths]);
  return (
    <div className="labGrid">
      <section className="labBox">
        <h3>Changed paths</h3>
        <p>
          Preview Northstar’s dependency map. Enter one repository path per
          line.
        </p>
        <textarea
          aria-label="Changed paths"
          value={paths}
          onChange={(e) => change(e.target.value)}
          rows={5}
        />
        {Object.entries({
          "Shared validator": "shared/amount.py\nbank/settlement.py",
          "Portal contract": "app/portal/page.tsx\ncontracts/payment.json",
          "Unknown dependency": "config/limits.json\nnew/handler.py",
          Documentation: "README.md",
        }).map(([label, value]) => (
          <button
            key={label}
            className="labOption"
            onClick={() => change(value)}
          >
            {label}
            <ChevronRight />
          </button>
        ))}
      </section>
      <section className="labBox" aria-live="polite">
        <small>Preview · Reviewed relationships</small>
        <h2>{graph?.affected.length ?? 0} affected requirements</h2>
        {err && <p role="alert">{err}</p>}
        {graph?.unknown.map((n) => (
          <p className="warnText" key={n}>
            Unmapped · {n} prevents a Ready verdict.
          </p>
        ))}
        {!!graph?.docs.length && (
          <p>
            Documentation-only paths receive separate review ·{" "}
            {graph.docs.join(", ")}
          </p>
        )}
        {graph?.routes.map((r) => (
          <details key={r.path + r.requirement} className="pathLab">
            <summary>
              {r.requirement} · {r.journey}
              <code>
                {r.path} → {r.chain.join(" → ")}
              </code>
            </summary>
            <p>
              {r.owner} · {r.api} · Checks {r.tests.join(", ")}
            </p>
            <a href={"/?project=recovery#map/" + r.requirement}>
              See reference checks <ArrowUpRight />
            </a>
          </details>
        ))}
        {!!graph?.excluded.length && (
          <p>Outside this change · {graph.excluded.join(", ")}</p>
        )}
        <p>
          Overlapping paths count once. Previewing a change never updates the
          release decision.
        </p>
      </section>
    </div>
  );
}
type Budget = {
  selected: string[];
  spent: number;
  open_critical: string[];
  options: {
    id: string;
    title: string;
    reason: string;
    requirement: string;
    cost: number;
    status: string;
  }[];
};
function Planner({ run }: { run: number }) {
  const [slots, limit] = useState(1),
    [ms, budget] = useState(60000),
    [lines, set] = useState(""),
    [done, mark] = useState<string[]>([]),
    [plan, save] = useState<Budget>(),
    [error, warn] = useState("");
  useEffect(() => {
    let active = true;
    warn("");
    request<Budget>("reviews/" + run + "/plan", {
      slots,
      budget_ms: ms,
      lines: lines ? [lines] : [],
      completed: done,
    })
      .then((r) => {
        if (active) save(r);
      })
      .catch((e) => {
        if (active) warn(e.message);
      });
    return () => {
      active = false;
    };
  }, [run, slots, ms, lines, done]);
  return (
    <div className="labGrid">
      <section className="labBox">
        <h3>
          <Timer />
          Test budget
        </h3>
        <label>
          Change to investigate
          <select value={lines} onChange={(e) => set(e.target.value)}>
            <option value="">Original settlement diff</option>
            <option>inclusive balance boundary</option>
            <option>settled payment replay</option>
            <option>remaining balance authorization</option>
            <option>second timeout</option>
            <option>overdraft limit</option>
          </select>
        </label>
        <label>
          Available test slots
          <select value={slots} onChange={(e) => limit(Number(e.target.value))}>
            {[1, 2, 3, 4, 5, 6, 7].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label>
          Time limit in milliseconds
          <input
            type="number"
            min="0"
            max="60000"
            value={ms}
            onChange={(e) =>
              budget(
                Math.max(
                  0,
                  Math.min(60000, Math.floor(Number(e.target.value))),
                ),
              )
            }
          />
        </label>
        <p>
          Cost uses the slowest observed execution per scenario on the original
          local API replay. It excludes runner startup.
        </p>
        <details>
          <summary>Already checked ({done.length})</summary>
          {Object.entries(scenarios).map(([id, title]) => (
            <label className="labCheckbox" key={id}>
              <input
                type="checkbox"
                checked={done.includes(id)}
                onChange={() =>
                  mark(
                    done.includes(id)
                      ? done.filter((k) => k !== id)
                      : [...done, id],
                  )
                }
              />
              {title}
            </label>
          ))}
        </details>
      </section>
      <section className="labBox" aria-live="polite">
        <small>Experimental · Advisory only</small>
        <h2>
          {plan?.selected.length} selected · {plan?.spent} ms
        </h2>
        {error && <p>{error}</p>}
        {plan?.open_critical.length ? (
          <p className="warnText">
            Critical checks outside the plan ·{" "}
            {plan.open_critical.map((id) => scenarios[id]).join(", ")}
          </p>
        ) : (
          <p>All critical checks fit the plan or were marked complete.</p>
        )}
        {plan?.options.map((o) => (
          <div className="statLine" key={o.id}>
            <div>
              <b>{o.title}</b>
              <p>
                {o.requirement} ·{" "}
                {o.reason.replace(
                  "related assertion covered",
                  "overlaps a planned or completed check",
                )}
              </p>
            </div>
            <span className={o.status === "Selected" ? "passLabel" : ""}>
              {o.status} · {o.cost} ms
            </span>
          </div>
        ))}
        <p>
          Change terms, severity, overlap and duration determine the order.
          Required checks stay required.
        </p>
      </section>
    </div>
  );
}
