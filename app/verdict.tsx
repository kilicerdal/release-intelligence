import {
  BookOpen,
  ArrowRight,
  ArrowUpRight,
  FileCode2,
  Waypoints,
  TriangleAlert,
  ShieldCheck,
} from "lucide-react";
import type { Data, Row } from "./assessment";
function Terrain() {
  return (
    <svg
      aria-hidden="true"
      className="terrain"
      viewBox="0 0 460 190"
      preserveAspectRatio="none"
    >
      <defs>
        <pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r=".85" fill="#d99942" opacity=".5" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#dots)" />
      {Array.from({ length: 33 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${152 + i * 2} Q55 ${153 + i * 2} 103 ${122 + i * 3} T185 ${116 + i * 3} C244 ${138 + i * 2} ${279 - i * 2} ${46 + i * 5} ${327 - i} ${54 + i * 5} S401 ${128 + i * 1.8} 470 ${83 + i * 3}`}
          fill="none"
          stroke="#df9937"
          strokeWidth=".95"
          opacity=".48"
        />
      ))}
      <path
        className="trail"
        d="M94 173Q159 131 219 146T278 110Q252 92 327 54"
        stroke="#ad6011"
        strokeWidth="1.6"
        fill="none"
        strokeDasharray="5 5"
      />
      <path className="trail" d="M327 54V18" stroke="#814713" strokeWidth="2" />
      <path d="M328 18l27 8-27 9" fill="#e88b15" />
      {[
        [94, 173],
        [219, 146],
        [278, 110],
        [327, 54],
      ].map(([x, y]) => (
        <circle
          key={x}
          cx={x}
          cy={y}
          r="4"
          fill="white"
          stroke="#ba6c14"
          strokeWidth="2"
        />
      ))}
    </svg>
  );
}

export function Verdict({
  d,
  demo,
  gaps,
  show,
  change,
  impact,
  decision,
}: {
  d: Data;
  demo: boolean;
  gaps: Row[];
  show: (row: Row) => void;
  change: () => void;
  impact: (key: string) => void;
  decision: React.ReactNode;
}) {
  const passed = d.tests.filter((t) => t.status === "passed").length;
  const probe = d.runs.find(
    (r) => r.probe && r.revision === d.revision && !r.expired,
  );
  return (
    <section
      className={
        "banner " +
        (demo
          ? "amber"
          : d.failures.length
            ? "failureBanner"
            : d.status === "Ready"
              ? "safeBanner"
              : "")
      }
    >
      {demo && <Terrain />}
      <small>
        {d.probe
          ? "Follow-up experiment · Excluded from candidate CI"
          : "Release assessment"}
      </small>
      <h2>
        {d.status === "Ready" ? <ShieldCheck /> : <TriangleAlert />}
        {d.status}
      </h2>
      <p>
        {demo
          ? "All " +
            passed +
            (d.changed
              ? " tests passed. " +
                d.hits.length +
                " reached the changed line, but none checked for a second debit after a timeout."
              : " tests passed. No test checks for a second debit after a timeout.")
          : !d.valid
            ? d.issues?.length
              ? d.issues.join(" · ")
              : "Run the checks again to collect current evidence."
            : !d.green
              ? d.probe &&
                d.failures.some(
                  (f) =>
                    f.test === "test_timeout_retry" &&
                    f.signal ===
                      "Debit invariant failed: expected 97500 cents, observed 95000 cents",
                )
                ? "The timeout test expected $975 after one $25 payment. The account held $950 after the retry."
                : "Inspect the failed checks before deciding."
              : gaps.length
                ? "Some changed requirements lack passing evidence."
                : "All mapped requirements have passing evidence."}
      </p>
      {demo && (
        <div className="links">
          <a
            href={`/?run=${d.id}#SET-104`}
            onClick={(e) => {
              e.preventDefault();
              show(gaps.find((g) => g.key === "SET-104")!);
            }}
          >
            <BookOpen />
            Inspect the gap · SET-104
            <ArrowUpRight />
          </a>
          <a
            href={`/?run=${d.id}#change`}
            onClick={(e) => {
              e.preventDefault();
              change();
            }}
          >
            <FileCode2 />
            settlement.py
            <ArrowUpRight />
          </a>
          <button onClick={() => impact("SET-104")}>
            <Waypoints />
            Trace coverage
          </button>
          {probe && (
            <a href={"/?run=" + probe.id}>
              View retry experiment <ArrowRight />
            </a>
          )}
        </div>
      )}
      <div className="verdictDecision">{decision}</div>
    </section>
  );
}
