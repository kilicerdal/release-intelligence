"use client";

import { useRef, useState } from "react";
import { flushSync } from "react-dom";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Download,
  GitPullRequest,
  AlertCircle,
} from "lucide-react";
import { Outside, packages, PolicyReason } from "../proof/Center";
import version from "../release.json";
import release from "../../evaluation/publication/release.json";
import evidence from "../../evaluation/publication/main-summary.json";
import intake from "../../evaluation/publication/intake.json";
import replay from "../../evaluation/publication/repeatability.json";
import comparison from "../../evaluation/policy-comparison.json";

const repo = "https://github.com/" + comparison.repository;
const run = repo + "/actions/runs/";
const { main, proposal } = release.runs;
const { ci } = evidence.runs;
const passed = ci.passed.toLocaleString("en-US");
const [failure] = intake.cases;
const scenes = [
  {
    name: "Failure",
    label: "WebKit · phone layout",
    title: "The warning never appeared",
    body: "The JUnit report omitted a required test. WebKit timed out waiting for the warning. The job identified the failed expectation. It couldn’t tell me which earlier interaction went wrong.",
    signal: "Hold the release",
    source: "Open the failed run",
    url: run + release.firstRun,
    metric: "1 timeout",
    context: "of " + intake.counts.tests + " Playwright checks",
    detail: failure.source + ":" + failure.stack_line,
    evidence: "Expected “PAY-22 has missing evidence”",
  },
  {
    name: "Repair",
    label: "Intake · first edit",
    title: "Focus moved before typing",
    body: "I selected Repository as soon as it became editable. A delayed callback moved focus to the heading. I moved that focus into navigation and checked the typed value, submitted mapping, API response and warning.",
    signal: "24 of 24 repeats passed",
    source: "Inspect the fix",
    url: repo + "/commit/" + release.fixCommit,
    metric: "3 browsers",
    context: "8 repeats in each after the fix",
    detail: "− Focus on the next frame",
    evidence: "+ Focus during navigation",
  },
  {
    name: "Rerun",
    label: "Final proposal · attempt " + proposal.attempt,
    title: "One revision, one attempt",
    body: "An Ubuntu package download stalled for 22 minutes. I stopped that attempt and restarted every job on fresh runners. The proposed branch, merged files and recovery all passed together.",
    signal: "Ready for merge review",
    source: "Inspect the rerun",
    url: run + proposal.id + "/attempts/" + proposal.attempt,
    metric: passed + " passed",
    context: "on each of the two test runs",
    detail: "Branch · " + proposal.commit.slice(0, 8),
    evidence: "Tested tree · " + release.mergeTree.slice(0, 8),
  },
  {
    name: "Release",
    label: "Main · " + main.commit.slice(0, 8),
    title: "Verify the visitor’s copy",
    body: "I retested the merge on main. The tag points to that commit. I compared the live page to the approved HTML, completed the challenge, saved the corrected report and checked every download against its local copy.",
    signal: release.tag + " published",
    source: "Inspect the release",
    url: repo + "/releases/tag/" + release.tag,
    metric: release.downloads + " files",
    context: "matched byte for byte",
    detail: "Main · " + passed + " passed",
    evidence: "Recovery · same run and attempt",
  },
];

function Replay() {
  const [arm, setArm] = useState("deferred");
  const current = arm === "current";
  const intakeTrials = replay.intake.filter((r) => r.arm === arm);
  const kept = intakeTrials.filter((r) => r.retained).length;
  const queue = replay.queue.filter((r) => r.matched && r.restored);
  return (
    <section className="pub-sheet" aria-labelledby="pub-trials">
      <div className="pub-kicker">
        Follow-up · WebKit {replay.browserVersion}
      </div>
      <h2 id="pub-trials">Who kept keyboard focus?</h2>
      <p>
        At 390 × 844, I selected Repository before releasing pending animation
        frames. Then I typed. This controlled sequence tests the first edit.
      </p>
      <div role="group" aria-label="Focus timing" className="pub-switch">
        <button aria-pressed={!current} onClick={() => setArm("deferred")}>
          Original timing
        </button>
        <button aria-pressed={current} onClick={() => setArm("current")}>
          Fixed timing
        </button>
      </div>
      <div
        className="pub-trials"
        aria-live="polite"
        data-outcome={current ? "kept" : "lost"}
      >
        <div className="pub-kicker">First edit retained</div>
        <strong>
          {kept} of {intakeTrials.length}
        </strong>
        <div className="pub-dots" aria-hidden="true">
          {intakeTrials.map((r) => (
            <span key={r.trial}>{r.retained ? "✓" : "×"}</span>
          ))}
        </div>
        <p>
          {current
            ? "The field kept focus. The missing-test warning appeared in " +
              intakeTrials.filter((r) => r.warning).length +
              " trials."
            : "The heading took focus. The field stayed empty, so the test stopped before submitting."}
        </p>
      </div>
      <h3>What remains uncertain?</h3>
      <p>
        This reproduces a defect. The original failure log cannot confirm its
        cause. A separate queue timeout also remains unexplained.
      </p>
      <details>
        <summary>
          Queue replay · {queue.length} of {replay.queue.length} passed
        </summary>
        <p>
          Each trial matched the selected review ID to the API response and
          restored it after reload.
        </p>
        {["baseline", "parallel", "reordered"].map((key, i) => (
          <p key={key}>
            <b>{queue.filter((r) => r.arm === key).length} passed</b> ·{" "}
            {
              [
                "Single search",
                "Three clients at once",
                "Older response arrived last",
              ][i]
            }
          </p>
        ))}
      </details>
    </section>
  );
}

function Comparison() {
  const { proposals } = comparison;
  const [number, choose] = useState(6);
  const row = proposals.find((p) => p.number === number)!;
  return (
    <section className="pub-sheet" aria-labelledby="pub-policy">
      <div className="pub-kicker">
        Policy replay · {proposals.length} archived PRs
      </div>
      <h2 id="pub-policy">Which decision changes?</h2>
      <p>
        Each proposal lacked a tested merge. Compare the recorded decision with
        the {version.tag} policy applied to the same evidence.
      </p>
      <label className="pub-select">
        Compare a proposal
        <select value={number} onChange={(e) => choose(Number(e.target.value))}>
          {proposals.map((p) => (
            <option value={p.number} key={p.number}>
              #{p.number} · {packages[p.number - 1]}
              {p.before.decision !== p.after.decision ? " · Changed" : ""}
            </option>
          ))}
        </select>
      </label>
      <div aria-live="polite" aria-atomic="true">
        <div className="pub-verdict">
          {(["before", "after"] as const).map((side) => {
            const blocks = proposals.filter(
              (p) => p[side].decision === "BLOCK",
            ).length;
            return (
              <div key={side} data-decision={row[side].decision}>
                <span>
                  {side === "before" ? comparison.baseline : version.tag}
                </span>
                <strong>{row[side].decision}</strong>
                <small>
                  {blocks} of {proposals.length} blocked
                </small>
              </div>
            );
          })}
        </div>
        <PolicyReason row={row} />
      </div>
      <details>
        <summary>
          Files in PR #{number} · {row.changed.length}
        </summary>
        <ul>
          {row.changed.map((f) => (
            <li key={f}>
              <code>{f}</code>
            </li>
          ))}
        </ul>
      </details>
      <Outside url={run + row.runId}>View the original run</Outside>
    </section>
  );
}

export function Publication({
  offline = false,
  pdf,
}: {
  offline?: boolean;
  pdf: string;
}) {
  const [index, select] = useState(0);
  const scene = scenes[index];
  const heading = useRef<HTMLHeadingElement>(null);
  function advance() {
    flushSync(() => select((index + 1) % scenes.length));
    heading.current?.focus({ preventScroll: true });
    heading.current?.scrollIntoView({ block: "nearest" });
  }
  return (
    <main
      className="pub"
      tabIndex={-1}
      data-exercise="release-review"
      aria-labelledby="pub-title"
    >
      <div className="pub-top">
        <a href={offline ? "#home" : "/proof"}>
          <ArrowLeft size={16} aria-hidden="true" />
          {offline ? "All cases" : "Engineering evidence"}
        </a>
        <a
          download="Release-Intelligence-PR-9.pdf"
          href={"data:application/pdf;base64," + pdf}
        >
          <Download size={16} aria-hidden="true" />
          Case study PDF
        </a>
      </div>
      <header>
        <div className="pub-kicker">
          <GitPullRequest aria-hidden="true" size={16} />
          PR #{release.pull} · {release.tag} · Erdal Kilic
        </div>
        <h1 id="pub-title">Would I ship my own build?</h1>
        <p>
          One missing warning stopped the release. Follow the actual
          investigation, then compare how two policies judge the same dependency
          update.
        </p>
      </header>
      <section className="pub-record" aria-label="Publication timeline">
        <div role="group" aria-label="Select a stage" className="pub-steps">
          {scenes.map(({ name }, i) => (
            <button
              key={name}
              onClick={() => select(i)}
              aria-pressed={i === index}
            >
              <span>0{i + 1}</span>
              {name}
            </button>
          ))}
        </div>
        <div className="pub-scene" aria-live="polite" aria-atomic="true">
          <div>
            <div className="pub-kicker">{scene.label}</div>
            <h2 ref={heading} tabIndex={-1}>
              {scene.title}
            </h2>
            <p>{scene.body}</p>
            <Outside url={scene.url}>{scene.source}</Outside>
          </div>
          <div className="pub-observation" data-held={index === 0}>
            <b>
              {index === 0 ? (
                <AlertCircle size={17} aria-hidden="true" />
              ) : (
                <CheckCircle2 size={17} aria-hidden="true" />
              )}
              {scene.signal}
            </b>
            <strong>{scene.metric}</strong>
            <span>{scene.context}</span>
            <code>{scene.detail}</code>
            <code>{scene.evidence}</code>
          </div>
        </div>
        <div className="pub-foot">
          <span>28 December 2026 · Recorded evidence</span>
          <button onClick={advance}>
            {index === 3 ? "Start again" : "Next · " + scenes[index + 1].name}
            <ArrowRight size={16} aria-hidden="true" />
          </button>
        </div>
      </section>
      <div className="pub-grid">
        <Replay />
        <Comparison />
      </div>
      <section className="pub-sources" aria-label="Verification links">
        <h2>Check the release record</h2>
        <p>
          GitHub links require a connection. The comparisons and PDF work
          offline.
        </p>
        <div>
          <Outside url={repo + "/pull/" + release.pull}>Pull request</Outside>
          <Outside url={run + main.id}>Main checks</Outside>
          <Outside url={run + release.pages}>Live verification</Outside>
          <Outside
            url={repo + "/releases/download/" + release.tag + "/SHA256SUMS"}
          >
            Checksums
          </Outside>
        </div>
        <details>
          <summary>Commit and published HTML fingerprint</summary>
          <p>Release commit</p>
          <code>{main.commit}</code>
          <p>Published HTML · SHA-256</p>
          <code>{release.html}</code>
          <p>
            The fingerprint belongs to the original release. This interactive
            replay was added later.
          </p>
        </details>
      </section>
    </main>
  );
}
