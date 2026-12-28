"use client";

import { useState, useSyncExternalStore } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Download,
  FileCode2,
  Files,
  GitBranch,
  GitMerge,
  GitPullRequest,
  History,
  Search,
  ShieldAlert,
  Workflow,
} from "lucide-react";
import data from "../../evaluation/public/pr41.json";
import { usePageTitle, useRunQuery } from "../release";

const { repository, run, pull, files, jobs, assessment } = data;
const base = "https://github.com/" + repository;
const prUrl = base + "/pull/" + pull.number;
const runUrl = base + "/actions/runs/" + run.id;
const tabs = [
  { id: "files", title: "Changed files", icon: Files },
  { id: "jobs", title: "Workflow jobs", icon: Workflow },
  { id: "identity", title: "Run identity", icon: GitBranch },
];
function subscribe(notify: () => void) {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
}
function stamp(value: string) {
  return value.slice(0, 10) + " · " + value.slice(11, 19) + " UTC";
}
function duration(start: string, stop: string) {
  const seconds = (Date.parse(stop) - Date.parse(start)) / 1000;
  return Math.floor(seconds / 60) + "m " + (seconds % 60) + "s";
}
function save() {
  const link = document.createElement("a");
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  link.download = "github-pr-" + pull.number + ".json";
  link.href = url;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
function External({ url, children }: { url: string; children: string }) {
  return (
    <a href={url} rel="noopener noreferrer" target="_blank">
      {children}
      <ArrowUpRight aria-hidden />
    </a>
  );
}

function FilesView() {
  const [sort, order] = useState("volume");
  const [testsOnly, toggle] = useState(false);
  const [selected, select] = useState(
    assessment.test_paths[0] ?? files[0].filename,
  );
  const testPath = (name: string) => assessment.test_paths.includes(name);
  const total = pull.additions + pull.deletions;
  const visible = files.filter((f) => !testsOnly || testPath(f.filename));
  const lines = (file: (typeof files)[number]) =>
    file.additions + file.deletions;
  visible.sort((a, b) =>
    sort === "volume"
      ? lines(b) - lines(a)
      : a.filename.localeCompare(b.filename, "en"),
  );
  const focus = visible.find((f) => f.filename === selected) ?? visible[0];
  const share = (n: number) => (total ? (n * 100) / total : 0);
  return (
    <section aria-label="File evidence" className="srp-sheet">
      <div className="srp-row">
        <div>
          <h3>
            {visible.length} of {pull.changed_files} files
          </h3>
          <p>Bars show each file’s share of the total line changes.</p>
        </div>
        <div className="srp-sort">
          <button aria-pressed={testsOnly} onClick={() => toggle(!testsOnly)}>
            Test paths only
          </button>
          <select
            aria-label="Sort files"
            value={sort}
            onChange={(e) => order(e.target.value)}
          >
            <option value="volume">Most changes</option>
            <option value="name">Filename</option>
          </select>
        </div>
      </div>
      <div className="srp-grid">
        <div className="srp-filelist" role="group" aria-label="Select a file">
          {visible.map((f) => (
            <button
              aria-pressed={focus?.filename === f.filename}
              key={f.filename}
              onClick={() => select(f.filename)}
            >
              <span>
                <FileCode2 aria-hidden />
                {f.filename.split("/").at(-1)}
              </span>
              <span className="srp-delta">
                +{f.additions} <span>−{f.deletions}</span>
              </span>
              <span className="srp-track">
                <i style={{ width: share(lines(f)) + "%" }} />
              </span>
            </button>
          ))}
        </div>
        {focus ? (
          <div role="status" className="srp-focus">
            <small>
              {testPath(focus.filename) ? "Test path" : "Other path"} ·{" "}
              {focus.status}
            </small>
            <code>{focus.filename}</code>
            <div className="srp-amount">
              {lines(focus)}{" "}
              <span>lines · {share(lines(focus)).toFixed(1)}% of changes</span>
            </div>
            <p>
              {testPath(focus.filename)
                ? "The path looks like a test. A successful job cannot establish whether it ran this file or checked the affected behavior."
                : "The filename did not match the test pattern. The snapshot contains change totals only. It cannot identify which test covered this file."}
            </p>
            <External
              url={
                base +
                "/blob/" +
                pull.head +
                "/" +
                focus.filename.split("/").map(encodeURIComponent).join("/")
              }
            >
              Open file at PR head
            </External>
          </div>
        ) : (
          <p>No test paths were identified in this snapshot.</p>
        )}
      </div>
    </section>
  );
}

function Jobs() {
  const [number, select] = useState(0);
  const [term, update] = useState("");
  const job = jobs[number];
  const steps = job.steps
    .map((item, i) => ({ ...item, index: i + 1 }))
    .filter((s) => s.name.toLowerCase().includes(term.trim().toLowerCase()));
  return (
    <section aria-label="Job evidence" className="srp-sheet">
      <div className="srp-row">
        <div>
          <h3>{run.name}</h3>
          <p>
            Attempt {run.attempt} · {run.event} · {run.conclusion}
          </p>
        </div>
        <External url={runUrl + "/attempts/" + run.attempt}>
          Open this attempt
        </External>
      </div>
      <div className="srp-jobs" role="group" aria-label="Select a job">
        {jobs.map((j, i) => (
          <button
            aria-pressed={i === number}
            key={j.id}
            onClick={() => {
              select(i);
              update("");
            }}
          >
            <span>
              <CheckCircle2 aria-hidden />
              {j.name}
            </span>
            <span>
              {j.conclusion} · {j.steps.length} steps ·{" "}
              {duration(j.started_at, j.completed_at)}
            </span>
          </button>
        ))}
      </div>
      <div className="srp-row srp-search">
        <div>
          <small>Job {job.id}</small>
          <h3>{job.name}</h3>
          <p>Started {stamp(job.started_at)}</p>
        </div>
        <label>
          <Search aria-hidden />{" "}
          <input
            type="search"
            value={term}
            onChange={(e) => update(e.target.value)}
            aria-label="Filter recorded steps"
            placeholder="Filter steps"
          />
        </label>
      </div>
      <div className="srp-row srp-labels">
        <b role="status">
          {steps.length} of {job.steps.length} recorded steps
        </b>
        <External url={runUrl + "/job/" + job.id}>Open job on GitHub</External>
      </div>
      {steps.length ? (
        <ol className="srp-steps" aria-label="Recorded steps" tabIndex={0}>
          {steps.map((s) => (
            <li key={s.index} value={s.index}>
              <div>
                <span>{s.name}</span>
                <b>{s.conclusion}</b>
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className="srp-none">
          No matching steps.{" "}
          <button onClick={() => update("")}>Clear filter</button>
        </p>
      )}
      <p className="srp-fine">
        Step names and conclusions come from GitHub. A successful checkout step
        alone cannot identify the tree the job actually tested.
      </p>
    </section>
  );
}

function Identity() {
  return (
    <section className="srp-sheet" aria-label="Run identity">
      <div className="srp-row">
        <div>
          <h3>{assessment.association}</h3>
          <p>
            The recorded branch and head SHA agree across the pull request and
            the run.
          </p>
        </div>
        <External url={base + "/commit/" + pull.head}>
          View head commit
        </External>
      </div>
      <dl className="srp-record">
        {[
          ["Repository", repository],
          ["Branch", pull.branch],
          ["PR base", pull.base],
          ["PR head", pull.head],
          ["Run head", run.head],
          ["Workflow", run.path],
          ["Run ID", String(run.id) + " · Attempt " + run.attempt],
          ["Workflow created", stamp(run.created_at)],
          ["PR merged", pull.merged_at ? stamp(pull.merged_at) : "Unavailable"],
          ["Snapshot captured", stamp(data.observed)],
        ].map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="srp-context">
        <History aria-hidden />
        <div>
          <b>Evidence boundary</b>
          <p>
            {run.links.length
              ? "GitHub associated the run with the pull request."
              : "The GitHub response contained no direct pull request link for this run. Association rests on the repository, branch, event and matching head."}{" "}
            The run metadata cannot establish the checked-out revision, the
            executed assertions or the behavior covered. A release review still
            needs a matching test report tied to the exact checkout.
          </p>
        </div>
      </div>
    </section>
  );
}

export function SourceReview() {
  const query = useRunQuery();
  const hash = useSyncExternalStore(
    subscribe,
    () => location.hash,
    () => null,
  );
  const tab = tabs.find((t) => hash === "#" + t.id) ?? tabs[0];
  usePageTitle(hash === null ? "" : tab.title + " · Public pull request");
  return (
    <main className="src-review">
      <div className="srp-row srp-top">
        <div>
          <small>Public GitHub data · Read-only snapshot</small>
          <h1>Pull request replay</h1>
        </div>
        <button onClick={save}>
          <Download aria-hidden /> Download JSON
        </button>
      </div>
      <section className="srp-hero" aria-label="Public pull request">
        <div className="srp-story">
          <div className="srp-repo">
            <GitPullRequest aria-hidden />
            <span>
              {repository} <b>#{pull.number}</b>
            </span>
          </div>
          <h2>{pull.title}</h2>
          <div className="srp-meta">
            <span>
              <GitMerge aria-hidden />
              {pull.merged_at ? "Merged" : pull.state}
            </span>
            <span>{pull.changed_files} files</span>
            <span>
              +{pull.additions} −{pull.deletions}
            </span>
            <span>
              <GitBranch aria-hidden />
              {pull.head.slice(0, 8)}
            </span>
          </div>
          <div className="srp-links">
            <External url={prUrl}>Pull request</External>
            <External url={runUrl}>GitHub Actions run</External>
          </div>
        </div>
        <div className="srp-review">
          <span>
            <CheckCircle2 aria-hidden />
            {assessment.successful_jobs} of {run.job_count} jobs succeeded
          </span>
          <b>
            <ShieldAlert aria-hidden />
            {assessment.verdict}
          </b>
          <p>{assessment.reason}</p>
        </div>
      </section>
      <p className="srp-note">
        These jobs ran in <b>{repository.split("/")[1]}</b>. They provide no
        hosted CI result for Release Intelligence. Recorded{" "}
        {stamp(data.observed)}.
      </p>
      <div
        role="navigation"
        aria-label="Pull request evidence"
        className="srp-tabs"
      >
        {tabs.map(({ title, id, icon: Icon }) => (
          <a
            key={id}
            href={"#" + id}
            aria-current={hash !== null && id === tab.id ? "page" : undefined}
          >
            <Icon aria-hidden />
            {title}
          </a>
        ))}
      </div>
      {tab.id === "files" ? (
        <FilesView />
      ) : tab.id === "jobs" ? (
        <Jobs />
      ) : (
        <Identity />
      )}
      <div className="srp-row srp-footer">
        <a href={"/studio" + query}>
          <ArrowLeft aria-hidden />
          Interactive tour
        </a>
        <a href={"/" + query}>
          Local assessment <ArrowRight aria-hidden />
        </a>
      </div>
    </main>
  );
}
