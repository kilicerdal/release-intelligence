import { useState, useEffect } from "react";
import {
  GitPullRequest,
  FileCheck2,
  TestTubes,
  ListChecks,
  CircleDollarSign,
  Database,
  Network,
  BrainCircuit,
  ClipboardCheck,
  Workflow,
  ArrowRight,
  Play,
  Pause,
  RotateCcw,
  SkipForward,
  CodeXml,
  type LucideIcon,
} from "lucide-react";

type Point = {
  label: string;
  title: string;
  icon: LucideIcon;
  text: string;
  source: string;
  detail: string;
  url: string;
  evidence: string;
  next: number[];
};
const impact: Point[] = [
  {
    label: "01 · Diff",
    title: "Debit key",
    icon: CodeXml,
    text: "Each attempt now gets a different key. A retry for one transfer can look like a second debit.",
    source: "bank/settlement.py",
    detail: "Key now combines transfer ID and attempt number",
    url: "/#change",
    evidence: "Review the change",
    next: [1, 2],
  },
  {
    label: "02 · Requirement",
    title: "SET-104",
    icon: FileCheck2,
    text: "If the response is lost after a committed debit, a retry for the same payment must settle exactly once.",
    source: "assurance/graph.json",
    detail: "One transfer → one posting → one correct balance",
    url: "/#map/SET-104",
    evidence: "Open the requirement",
    next: [3],
  },
  {
    label: "03 · Execution",
    title: "3 line hits",
    icon: TestTubes,
    text: "Four of the nine tests call settlement. Three execute the edited line. None recreates a lost confirmation followed by a retry.",
    source: "observations.py",
    detail: "6 API checks + 3 browser journeys = 9 passes",
    url: "/#tests",
    evidence: "Inspect the nine checks",
    next: [3],
  },
  {
    label: "04 · Proof",
    title: "0 direct tests",
    icon: ListChecks,
    text: "A retry after a confirmed success is a different path. SET-104 needs a lost response after commit, followed by another request using the same ID.",
    source: "tests/probe_timeout.py",
    detail: "Separate diagnostic → HTTP 504, then HTTP 200",
    url: "/#map/SET-104",
    evidence: "Inspect direct coverage",
    next: [4],
  },
  {
    label: "05 · Exposure",
    title: "$25 shortfall",
    icon: CircleDollarSign,
    text: "The separate diagnostic finds $950 instead of $975. A second debit explains the shortfall. The demonstration uses synthetic money.",
    source: "bank/repaired.py",
    detail: "$1,000 − $25 = $975 expected · $950 observed",
    url: "/workbench",
    evidence: "Inspect the repairs",
    next: [],
  },
];
const architecture: Point[] = [
  {
    label: "01 · Collect",
    title: "Test suites",
    icon: Workflow,
    text: "Python API tests, browser journeys and separate Java contracts produce reports with revision and scenario context. A failed run must remain distinguishable from an interrupted one.",
    source: "collect.py · assurance/runner.py",
    detail: "Input → observed calls, assertions, screenshots and JUnit",
    url: "/#tests",
    evidence: "Browse results",
    next: [2],
  },
  {
    label: "02 · Import",
    title: "GitHub PR",
    icon: GitPullRequest,
    text: "The Northstar importer checks the pull request, workflow attempt and candidate archive against the tested commit. The separate public viewer only reads job and file metadata.",
    source: "github_import.py · assurance/public_review.py",
    detail: "External workflow → read-only import → local snapshot",
    url: "/source",
    evidence: "Inspect a public workflow",
    next: [2],
  },
  {
    label: "03 · Evidence",
    title: "PostgreSQL",
    icon: Database,
    text: "FastAPI validates artifacts and stores the normalized snapshot, policy inputs and review index in one transaction. A missing or inconsistent record cannot clear a release.",
    source: "artifacts.py · schema.sql",
    detail: "Storage → revision, bytes, policy, provenance and review history",
    url: "/reviews",
    evidence: "Open the review queue",
    next: [3, 4],
  },
  {
    label: "04 · Policy",
    title: "Release rules",
    icon: Network,
    text: "The decision engine maps affected behavior to direct assertions. It distinguishes missing proof from invalid or stale evidence. A model cannot override the status.",
    source: "intelligence.py · assurance/impact.py",
    detail: "Assessment → Ready / Needs review / Insufficient evidence",
    url: "/",
    evidence: "Open the assessment",
    next: [5],
  },
  {
    label: "05 · Optional",
    title: "AI analysis",
    icon: BrainCircuit,
    text: "The local model or a manual packet may suggest a test. A separate validator checks citations. Replays establish what a selected test actually exposes.",
    source: "analyst.py · assurance/lab",
    detail: "Suggestions only → no permission to approve or deploy",
    url: "/arena",
    evidence: "Compare the reviewers",
    next: [5],
  },
  {
    label: "06 · Decision",
    title: "Human review",
    icon: ClipboardCheck,
    text: "The Next.js dashboard presents evidence, recommendations and earlier decisions. FastAPI checks identity, scope, freshness and record version again before accepting a review.",
    source: "server.py · app/reviews/page.tsx",
    detail: "Review receipt → decision, rationale and evidence reference",
    url: "/reviews",
    evidence: "Explore the decision log",
    next: [],
  },
];
const layouts = [
  [
    [11.5, 50],
    [37, 24],
    [37, 76],
    [62.5, 50],
    [88, 50],
  ],
  [
    [11.5, 24],
    [11.5, 76],
    [37, 50],
    [62.5, 24],
    [62.5, 76],
    [88, 50],
  ],
];
const traces = [
  {
    name: "Northstar · Policy",
    steps: [0, 2, 3, 5],
    notes: [
      "Nine checks pass. Three execute the changed debit key.",
      "The snapshot ties the observed calls to the current revision.",
      "SET-104 lacks a retry assertion after a committed debit. Status stays Needs review.",
      "A reviewer can request a repair and record the rationale. Nothing deploys.",
    ],
  },
  {
    name: "Northstar · AI suggestion",
    steps: [0, 2, 4, 5],
    notes: [
      "The missing retry is the question to investigate.",
      "Evidence provides the test list, changed lines and current revision.",
      "The reviewer can inspect a proposed test and its citation. A suggestion provides no release approval.",
      "A person checks the proposed test against the original requirement before deciding.",
    ],
  },
  {
    name: "Public PR #41 · Metadata only",
    steps: [1],
    notes: [
      "Stopped at import. Both jobs passed on a matching branch and head. No tested-tree assertion archive was imported. This observation stays outside the approval database.",
    ],
  },
];
export function MapView({
  system,
  offline,
  next,
}: {
  system: boolean;
  offline: boolean;
  next: () => void;
}) {
  const [active, select] = useState(0);
  const [path, setPath] = useState(0);
  const [position, seek] = useState(0);
  const [playing, play] = useState(false);
  const route = traces[path];
  const last = route.steps.length - 1;
  const current = route.steps[position];
  function move(n: number) {
    seek(n);
    select(route.steps[n]);
    play(false);
  }
  useEffect(() => {
    if (!playing) return;
    if (position >= last) {
      play(false);
      return;
    }
    const timer = window.setTimeout(() => {
      seek(position + 1);
      select(route.steps[position + 1]);
    }, 3000);
    return () => window.clearTimeout(timer);
  }, [playing, position, last, route]);
  const graph = system ? architecture : impact;
  const item = graph[active],
    coords = layouts[system ? 1 : 0];
  return (
    <>
      <div className="st-headline">
        <div>
          <div className="st-eyebrow">
            {system
              ? "Full application · Architecture"
              : "Simulated PR #184 · Release impact"}
          </div>
          <h2>
            {system
              ? "How the decision is made."
              : "What did those tests prove?"}
          </h2>
        </div>
        <p>
          {system
            ? "Follow two evidence sources into one review. AI analysis is optional."
            : "Follow the changed key through the requirement and its tests to the financial risk."}{" "}
          Select a node to inspect it.
        </p>
      </div>
      <div className="st-panel">
        {system && (
          <div className="st-flow">
            <div className="st-row">
              <label>
                Evidence path
                <select
                  value={path}
                  onChange={(e) => {
                    const id = Number(e.target.value);
                    setPath(id);
                    seek(0);
                    play(false);
                    select(traces[id].steps[0]);
                  }}
                >
                  {traces.map((t, i) => (
                    <option key={i} value={i}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </label>
              <div className="st-actions">
                <button
                  className="st-primary"
                  disabled={!last}
                  onClick={() => {
                    if (playing) play(false);
                    else {
                      if (position === last) move(0);
                      else select(current);
                      play(true);
                    }
                  }}
                >
                  {playing ? <Pause /> : <Play />}
                  {playing
                    ? "Pause flow"
                    : position === last && last > 0
                      ? "Replay flow"
                      : "Play flow"}
                </button>
                <button
                  aria-label="Next stage"
                  disabled={position === last}
                  onClick={() => move(position + 1)}
                >
                  <SkipForward />
                </button>
                <button aria-label="Reset flow" onClick={() => move(0)}>
                  <RotateCcw />
                </button>
              </div>
            </div>
            <div className="st-steps" role="group" aria-label="Path stages">
              {route.steps.map((id, i) => (
                <button
                  key={id}
                  aria-current={i === position ? "step" : undefined}
                  onClick={() => move(i)}
                >
                  {i + 1} · {graph[id].title}
                </button>
              ))}
            </div>
            <div className="st-event" aria-live="polite">
              <b>{!last ? "Insufficient evidence" : graph[current].title}</b>
              <p>{route.notes[position]}</p>
            </div>
          </div>
        )}
        <div
          className={"st-map" + (system ? " st-diagram" : "")}
          role="group"
          aria-label={system ? "System components" : "Impact graph"}
        >
          <svg
            viewBox="0 0 1000 240"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            {graph.flatMap(({ next }, i) =>
              next.map((j) => {
                const x = coords[i][0] * 10,
                  y = coords[i][1] * 2.4,
                  a = coords[j][0] * 10,
                  b = coords[j][1] * 2.4;
                return (
                  <path
                    key={i + "-" + j}
                    d={`M${x} ${y} C${(x + a) / 2} ${y} ${(x + a) / 2} ${b} ${a} ${b}`}
                    className={
                      system
                        ? position > 0 &&
                          route.steps[position - 1] === i &&
                          j === current
                          ? "hot st-arriving"
                          : route.steps
                                .slice(0, position)
                                .some(
                                  (from, k) =>
                                    from === i && route.steps[k + 1] === j,
                                )
                            ? "st-past"
                            : ""
                        : i === active || j === active
                          ? "hot"
                          : ""
                    }
                  />
                );
              }),
            )}
          </svg>
          {graph.map(({ label, title, icon: Icon }, i) => (
            <button
              type="button"
              key={label}
              style={{ left: coords[i][0] + "%", top: coords[i][1] + "%" }}
              aria-pressed={active === i}
              aria-controls="st-info"
              onClick={() => {
                play(false);
                select(i);
                if (system && route.steps.includes(i))
                  seek(route.steps.indexOf(i));
              }}
            >
              <Icon />
              <span>
                <small>{label}</small>
                <b>{title}</b>
              </span>
            </button>
          ))}
        </div>
        <div className="st-info" id="st-info" aria-live="polite">
          <div>
            <div className="st-eyebrow">{item.label}</div>
            <h3>{item.title}</h3>
            <p>{item.text}</p>
          </div>
          <div>
            <code>{item.source}</code>
            <strong>{item.detail}</strong>
            <p>
              {system && path === 2 && active === 1
                ? "Import stops here · no assertion archive"
                : item.next.length
                  ? "Feeds " +
                    item.next.map((n) => graph[n].title).join(" and ")
                  : system
                    ? "End of the review path"
                    : "Business impact"}
            </p>
            {!offline && (
              <a href={item.url}>
                {item.evidence}
                <ArrowRight />
              </a>
            )}
          </div>
        </div>
      </div>
      <div className="st-end">
        <p>
          {system
            ? "The portable demonstration runs entirely in your browser. This diagram describes the separate local stack."
            : "The failed diagnostic runs separately from the original nine green checks."}
        </p>
        <button onClick={next}>
          {system ? "View report" : "Simulate the retry"}
          <ArrowRight />
        </button>
      </div>
    </>
  );
}
