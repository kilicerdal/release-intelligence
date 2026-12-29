"use client";

import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  GitPullRequest,
  CheckCircle2,
  ExternalLink,
} from "lucide-react";
import portfolio from "../../evaluation/launch/portfolio.json";
import hosted from "../../evaluation/publication/main-summary.json";
import selfReview from "../../evaluation/self-review15.json";
import comparison from "../../evaluation/policy-comparison.json";
import version from "../release.json";

const { proposals } = selfReview;
const reports = portfolio.public;
const github = "https://github.com/";
const repo = github + "kilicerdal/release-intelligence";
const suites = hosted.runs.ci;
const titles = ["Verification", "Public pull requests", "Our own changes"];
export const packages = [
  "Node.js",
  "Maven Compiler",
  "Python",
  "Maven Surefire",
  "Setup Java",
  "esbuild",
  "Checkout",
  "MCP",
];
export function Outside({ url, children }: { url: string; children: string }) {
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={children + " (opens in new tab)"}
    >
      {children}
      <ExternalLink size={15} aria-hidden="true" />
    </a>
  );
}

function Projects() {
  const [index, select] = useState(0);
  const item = reports[index];
  const url = github + item.repo;
  return (
    <section className="pc-sheet">
      <label>
        Compare public records
        <select value={index} onChange={(e) => select(Number(e.target.value))}>
          {reports.map((project, i) => (
            <option value={i} key={project.repo}>
              {project.label} · #{project.number}
            </option>
          ))}
        </select>
      </label>
      <div aria-live="polite">
        <h2>{item.title}</h2>
        <p>
          {item.files} changed files · {item.test_paths.length} test paths ·{" "}
          {item.successful_jobs} of {item.jobs} jobs succeeded in the selected
          run. Snapshot from {item.observed}.
        </p>
        <div className="pc-signal">
          <strong>{item.verdict}</strong>
          <p>
            {item.reason} Request a test report bound to the tested commit and a
            failing control for the changed behavior.
          </p>
        </div>
        <ul>
          {item.test_paths.map((path) => (
            <li key={path}>
              <Outside url={url + "/blob/" + item.head + "/" + path}>
                {path}
              </Outside>
            </li>
          ))}
        </ul>
        <div className="pc-links">
          <Outside url={url + "/pull/" + item.number}>Inspect the PR</Outside>
          <Outside
            url={
              url +
              "/actions/runs/" +
              item.workflow +
              "/attempts/" +
              item.attempt
            }
          >
            Workflow attempt
          </Outside>
        </div>
      </div>
    </section>
  );
}

export function PolicyReason({
  row,
}: {
  row: (typeof comparison.proposals)[number];
}) {
  const inputs = row.changed.filter((file) =>
    comparison.imageInputs.includes(file),
  );
  return (
    <p>
      {inputs.length ? (
        <>
          Docker reads <b>{inputs.join(" and ")}</b> when building the image.
          The {version.tag} policy requires a hosted startup and restart check
          for these files. The branch checks passed, but the archive lacks that
          evidence. The image’s behavior remains unknown.
        </>
      ) : row.before.missing.includes("runtime::image") ? (
        "Both policies require a hosted startup and restart check for this image. The archive lacks that check."
      ) : (
        "These files trigger no additional image check. Both policies still require a tested merge."
      )}
    </p>
  );
}

function OurChanges() {
  const [index, select] = useState(0);
  const pr = proposals[index];
  const record = portfolio.reviews.find((row) => row.number === pr.number)!;
  const replay = comparison.proposals.find((row) => row.head === pr.head)!;
  return (
    <section className="pc-sheet">
      <p className="pc-summary">
        {comparison.baseline} policy ·{" "}
        <span className="pc-gaps">{portfolio.summary}</span>
      </p>
      <label>
        Review a captured dependency change
        <select value={index} onChange={(e) => select(Number(e.target.value))}>
          {proposals.map((item, i) => (
            <option value={i} key={item.number}>
              #{item.number} · {packages[item.number - 1]}
            </option>
          ))}
        </select>
      </label>
      <div aria-live="polite">
        <h2>The branch passed. What would merge?</h2>
        <p>
          GitHub tested <code>{pr.tested.slice(0, 8)}</code> on attempt{" "}
          {pr.attempt}. The proposed head was <code>{pr.head.slice(0, 8)}</code>{" "}
          against base <code>{pr.base.slice(0, 8)}</code>.
        </p>
        <div className="pc-pair pc-policies" aria-atomic="true">
          <article className="pc-signal" data-decision={record.decision}>
            <h3>{comparison.baseline} · Recorded policy</h3>
            <strong>
              {record.decision} ·{" "}
              {record.missing.length
                ? "Merge run and hosted image check needed"
                : "Merge run needed"}
            </strong>
            <p>Mapped rules · {record.policy.join(" · ")}</p>
          </article>
          <article className="pc-risk" data-decision={replay.after.decision}>
            <h3>{version.tag} · Policy replay</h3>
            <strong>
              {replay.after.decision} ·{" "}
              {replay.before.decision === replay.after.decision
                ? "Same decision"
                : "Decision changed"}
            </strong>
            <PolicyReason row={replay} />
          </article>
        </div>
        <p>
          {pr.changed.includes("Dockerfile")
            ? "Separate local startup and restart tests passed. The CI record still lacks those observations."
            : pr.changed.includes("examples/java/pom.xml")
              ? "Both Java proposals change the suite fingerprint. Test the resolved file with both upgrades."
              : "A passing result for the branch covers only that revision. Test the combined tree before merging."}
        </p>
        <details key={pr.head}>
          <summary>
            {pr.changed.length} changed{" "}
            {pr.changed.length === 1 ? "file" : "files"}
          </summary>
          <ul>
            {pr.changed.map((f) => (
              <li key={f}>
                <code>{f}</code>
              </li>
            ))}
          </ul>
        </details>
        <div className="pc-links">
          <Outside url={repo + "/pull/" + pr.number}>View proposal</Outside>
          <Outside
            url={
              repo + "/actions/runs/" + pr.run_id + "/attempts/" + pr.attempt
            }
          >
            Inspect recorded run
          </Outside>
        </div>
      </div>
    </section>
  );
}

export function Center({ offline = false }: { offline?: boolean }) {
  const [view, select] = useState(0);
  const [detail, inspect] = useState(0);
  const records = [
    [
      "Python",
      suites.suites.pytest,
      "Service behavior, evidence validation, policy and regression checks.",
    ],
    [
      "Java",
      suites.suites.java,
      "JUnit executions counted in the suite. Experimental builds are tracked separately.",
    ],
    [
      "Playwright",
      suites.suites.playwright,
      "231 browser cases on each of three engines, plus eight API checks.",
    ],
  ] as const;
  const selected = records[detail];
  return (
    <main
      aria-labelledby="evidence-heading"
      className="pc"
      data-exercise="engineering"
      tabIndex={-1}
    >
      <div className="pc-top">
        <a href={offline ? "#home" : "/challenge"}>
          <ArrowLeft size={16} />
          All cases
        </a>
        <Outside url={repo}>Erdal Kilic · GitHub</Outside>
      </div>
      <header className="pc-hero">
        <span>Engineering evidence</span>
        <h1 id="evidence-heading">What did the green checks prove?</h1>
        <p>
          Follow a passing result back to its commit. Then inspect a change
          where the job status alone leaves a question open.
        </p>
      </header>
      <div role="group" aria-label="Evidence views" className="pc-group">
        {titles.map((name, i) => (
          <button
            key={name}
            aria-pressed={view === i}
            onClick={() => select(i)}
          >
            {name}
          </button>
        ))}
      </div>
      {view === 1 ? (
        <Projects />
      ) : view === 2 ? (
        <OurChanges />
      ) : (
        <section className="pc-sheet">
          <div className="pc-status">
            <CheckCircle2 size={19} />
            Verified snapshot · {hosted.commit.slice(0, 8)}
          </div>
          <h2>{suites.passed.toLocaleString("en-US")} passing executions</h2>
          <p>
            Published v15.0.0 on GitHub. Verification and crash recovery share a
            commit, run and attempt. Choose a suite to see its inventory
            fingerprint.
          </p>
          <div className="pc-matrix" role="group" aria-label="Test suites">
            {records.map(([name, row], i) => (
              <button
                key={name}
                aria-pressed={detail === i}
                onClick={() => inspect(i)}
              >
                <strong>{row.passed.toLocaleString("en-US")}</strong>
                {name}
              </button>
            ))}
          </div>
          <div aria-live="polite">
            <p>{selected[2]}</p>
            <code className="pc-hash">
              SHA-256 · {selected[1].inventory_sha256}
            </code>
          </div>
          <div className="pc-links">
            <Outside
              url={
                repo +
                "/actions/runs/" +
                hosted.run_id +
                "/attempts/" +
                hosted.attempt
              }
            >
              View this run
            </Outside>
            <Outside
              url={repo + "/actions/workflows/evidence.yml?query=branch%3Amain"}
            >
              Current main checks
            </Outside>
            <Outside
              url={repo + "/blob/" + hosted.commit + "/docs/VERIFICATION11.md"}
            >
              Recount offline
            </Outside>
          </div>
        </section>
      )}
      <section className="pc-links pc-jump" aria-label="Explore the evidence">
        {[
          ["Review PR #9", "release-review", "/publication"],
          ["Trace the architecture", "system-trace", "/architecture"],
          ["Review two timeouts", "regression-story", "/regression-story"],
          [
            "Replay a lost payment edit",
            "payment-focus",
            "/regression-story/payment",
          ],
          ["Compare AI decisions", "ai-evaluation", "/ai-evaluation"],
        ].map(([label, id, path]) => (
          <a href={offline ? "#" + id : path} key={id}>
            {label}
            <ArrowRight size={16} />
          </a>
        ))}
      </section>
      <p className="pc-foot">
        <GitPullRequest size={16} /> The PRs use public workflow metadata.
        Payment and AI experiments use controlled examples. Neither set
        establishes production readiness.
      </p>
    </main>
  );
}
