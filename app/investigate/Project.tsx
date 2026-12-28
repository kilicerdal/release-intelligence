import { useMemo, useState } from "react";
import { Download, ArrowRight } from "lucide-react";
import library from "../../evaluation/v10/library.json";

type Snapshot = {
  schema: string;
  repo: string;
  revisions: { name: string; id: string; tests: Record<string, string> }[];
  pairs: {
    base: string;
    head: string;
    files: {
      path: string;
      added: number | null;
      removed: number | null;
      patch: string;
    }[];
  }[];
};
const RESULTS_PER_REPORT = 3_000;
const PAGE_SIZE = 100;
const schema = "ri-review-2";

async function comparison(
  repo: string,
  base: string,
  head: string,
  paths: string[],
) {
  const bytes = new TextEncoder().encode(
    JSON.stringify([schema, repo, base, head, [...paths].sort()]),
  );
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return {
    base,
    head,
    digest: Array.from(new Uint8Array(hash), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join(""),
  };
}

function TestPicker({
  available,
  results,
  selected,
  onChange,
}: {
  available: string[];
  results: Record<string, string>;
  selected: Set<string>;
  onChange: (ids: string[]) => void;
}) {
  const [query, find] = useState(""),
    [filter, show] = useState("all"),
    [page, move] = useState(0);
  const term = query.trim().toLowerCase();
  const matches = available.filter(
    (id) =>
      id.toLowerCase().includes(term) &&
      (filter === "all" ||
        (filter === "attention" && results[id] !== "passed") ||
        (filter === "missing" && !results[id]) ||
        (filter === "selected" && selected.has(id))),
  );
  const current = Math.max(
    0,
    Math.min(page, Math.ceil(matches.length / PAGE_SIZE) - 1),
  );
  const start = current * PAGE_SIZE;
  const missing = available.filter((id) => !results[id]);
  const checkedMissing = missing.filter((id) => selected.has(id)).length;
  function change(id: string) {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange([...next]);
  }
  return (
    <>
      <div className="ix-row">
        <h3>Required tests</h3>
        <strong aria-live="polite">
          {selected.size} of {available.length} selected
        </strong>
      </div>
      <p>
        Checks from every revision are listed. Each selected check must pass on
        the head revision.
      </p>
      {missing.length > 0 && (
        <div className="ix-result">
          <b>{missing.length} missing from the head</b>
          <span>
            {checkedMissing} selected · {missing.length - checkedMissing}{" "}
            outside this requirement
          </span>
        </div>
      )}
      <div className="ix-grid">
        <label>
          Find by class or test name
          <input
            type="search"
            value={query}
            onChange={(e) => {
              find(e.target.value);
              move(0);
            }}
          />
        </label>
        <label>
          Show checks
          <select
            value={filter}
            onChange={(e) => {
              show(e.target.value);
              move(0);
            }}
          >
            <option value="all">All checks</option>
            <option value="attention">Missing or not passing</option>
            <option value="missing">Missing only</option>
            <option value="selected">Selected only</option>
          </select>
        </label>
      </div>
      <div className="ix-actions">
        <button className="ix-chip" onClick={() => onChange([...available])}>
          Select all checks
        </button>
        {(term || filter !== "all") && (
          <button
            disabled={!matches.length}
            className="ix-chip"
            onClick={() => onChange([...new Set([...selected, ...matches])])}
          >
            Add {matches.length} matching
          </button>
        )}
        <button
          className="ix-chip"
          disabled={!selected.size}
          onClick={() => onChange([])}
        >
          Clear selection
        </button>
      </div>
      <small>Select all includes every page, even when filtered.</small>
      <div className="ix-row">
        <strong role="status">
          {matches.length
            ? "Showing " +
              (start + 1) +
              "–" +
              Math.min(start + PAGE_SIZE, matches.length) +
              " of " +
              matches.length
            : "No matching checks"}
        </strong>
        {matches.length > PAGE_SIZE && (
          <div className="ix-actions">
            <button
              className="ix-chip"
              disabled={!current}
              onClick={() => move(current - 1)}
            >
              Previous checks
            </button>
            <button
              className="ix-chip"
              disabled={start + PAGE_SIZE >= matches.length}
              onClick={() => move(current + 1)}
            >
              Next checks
            </button>
          </div>
        )}
      </div>
      <div className="ix-scroll" key={start + "|" + filter + "|" + query}>
        {matches.slice(start, start + PAGE_SIZE).map((id) => (
          <label key={id} className="ix-check">
            <input
              type="checkbox"
              checked={selected.has(id)}
              onChange={() => change(id)}
            />
            <span>
              {id} ·{" "}
              <b className={results[id] === "passed" ? "ix-good" : "ix-bad"}>
                {results[id] ?? "missing"}
              </b>
            </span>
          </label>
        ))}
      </div>
    </>
  );
}

function Outcomes({ rows }: { rows: { id: string; outcome: string }[] }) {
  const [page, move] = useState(0);
  const start = page * PAGE_SIZE;
  return (
    <>
      {rows.length > PAGE_SIZE && (
        <div className="ix-actions">
          <button
            disabled={!page}
            className="ix-chip"
            onClick={() => move(page - 1)}
          >
            Previous results
          </button>
          <span role="status">
            {start + 1}–{Math.min(start + PAGE_SIZE, rows.length)} of{" "}
            {rows.length}
          </span>
          <button
            disabled={start + PAGE_SIZE >= rows.length}
            className="ix-chip"
            onClick={() => move(page + 1)}
          >
            Next results
          </button>
        </div>
      )}
      <div
        className="ix-scroll"
        key={start}
        tabIndex={0}
        role="region"
        aria-label="Reviewed test outcomes"
      >
        {rows.slice(start, start + PAGE_SIZE).map((r) => (
          <div className="ix-line" key={r.id}>
            <span>{r.id}</span>
            <b className={r.outcome === "passed" ? "ix-good" : "ix-bad"}>
              {r.outcome}
            </b>
          </div>
        ))}
      </div>
    </>
  );
}

const owner = /^[a-zA-Z0-9_-]+\/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$/;
const valid = (s: unknown, len: number) =>
  typeof s === "string" &&
  s.length > 0 &&
  s.length <= len &&
  s === s.trim() &&
  !/[\p{C}<>]/u.test(s);
const count = (n: unknown) =>
  n === null || (typeof n === "number" && Number.isSafeInteger(n) && n >= 0);
function read(body: string): Snapshot {
  const data = JSON.parse(body) as Snapshot;
  const { revisions, pairs } = data;
  if (
    data.schema !== "ri-project-1" ||
    !valid(data.repo, 150) ||
    !owner.test(data.repo) ||
    !Array.isArray(revisions) ||
    revisions.length < 2 ||
    revisions.length > 6 ||
    !Array.isArray(pairs) ||
    pairs.length !== revisions.length * (revisions.length - 1)
  )
    throw Error();
  const ids = new Set(revisions.map((r) => r.id));
  if (
    ids.size !== revisions.length ||
    new Set(revisions.map((r) => r.id.length)).size !== 1 ||
    new Set(revisions.map((r) => r.name)).size !== ids.size
  )
    throw Error();
  for (const r of revisions) {
    if (
      !valid(r.name, 120) ||
      !/^[a-zA-Z0-9_][a-zA-Z0-9_./~^+-]{0,119}$/.test(r.name) ||
      !valid(r.id, 64) ||
      !/^([a-f0-9]{40}|[a-f0-9]{64})$/.test(r.id) ||
      !r.tests ||
      typeof r.tests !== "object" ||
      Array.isArray(r.tests) ||
      Object.keys(r.tests).length > RESULTS_PER_REPORT
    )
      throw Error();
    for (const [id, state] of Object.entries(r.tests)) {
      const parts = id.split("::");
      if (
        !valid(id, 200) ||
        parts.length !== 2 ||
        parts.some((s) => !valid(s, 200)) ||
        !["passed", "error", "failure", "skipped"].includes(state)
      )
        throw Error();
    }
  }
  const keys = new Set<string>();
  for (const row of pairs) {
    if (
      !ids.has(row.base) ||
      !ids.has(row.head) ||
      row.base === row.head ||
      !Array.isArray(row.files) ||
      row.files.length > 200 ||
      new Set(row.files.map((f) => f.path)).size !== row.files.length
    )
      throw Error();
    keys.add(row.base + "/" + row.head);
    for (const f of row.files)
      if (
        !valid(f.path, 200) ||
        !/^[-.\w][\w ./@+-]*$/.test(f.path) ||
        f.path
          .split("/")
          .some((p) => !p || p === ".." || p === "." || p !== p.trim()) ||
        !count(f.added) ||
        !count(f.removed) ||
        typeof f.patch !== "string"
      )
        throw Error();
  }
  if (keys.size !== pairs.length) throw Error();
  return data;
}

function download(name: string, text: string, type: string) {
  const a = document.createElement("a");
  const href = URL.createObjectURL(new Blob([text], { type }));
  a.href = href;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 15000);
}
function escape(s: string) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
function junit(tests: Record<string, string>) {
  const doc = document.implementation.createDocument(null, "testsuite");
  doc.documentElement.setAttribute("tests", String(Object.keys(tests).length));
  for (const [key, state] of Object.entries(tests)) {
    const [group, name] = key.split("::");
    const item = doc.createElement("testcase");
    item.setAttribute("classname", group);
    item.setAttribute("name", name);
    if (state !== "passed") item.append(doc.createElement(state));
    doc.documentElement.append(item);
  }
  return new XMLSerializer().serializeToString(doc.documentElement);
}

function Wizard({ data, example }: { data: Snapshot; example: boolean }) {
  const [left, base] = useState(0),
    [right, head] = useState(1),
    [step, go] = useState(0);
  const [title, rename] = useState(
    example ? "Returns through the due date" : "",
  );
  const [key, assign] = useState(example ? "LOAN-14" : "");
  const [tests, select] = useState<string[]>([]);
  const [exportError, warn] = useState("");
  const [mapped, link] = useState<string[]>([]);
  const [workflow, setWorkflow] = useState(".github/workflows/tests.yml");
  const before = data.revisions[left],
    after = data.revisions[right];
  const pair = data.pairs.find(
    (r) => r.base === before.id && r.head === after.id,
  );
  const paths = pair?.files.map((f) => f.path) ?? [];
  const available = useMemo(
    () =>
      [...new Set(data.revisions.flatMap((r) => Object.keys(r.tests)))].sort(),
    [data],
  );
  const selected = new Set(tests);
  const outcomes = tests.map((id) => ({
    id,
    outcome: after.tests[id] ?? "missing",
  }));
  const outside = Object.entries(after.tests).filter(
    ([id, v]) => !selected.has(id) && v !== "passed",
  );
  const omitted = available.filter(
    (id) => !after.tests[id] && !selected.has(id),
  );
  const uncovered = paths.filter((p) => !mapped.includes(p));
  const bad = outcomes.filter((v) => v.outcome !== "passed");
  const block = bad.length > 0 || outside.length > 0 || uncovered.length > 0;
  const decision = block ? "BLOCK" : "MAPPED CHECKS PASSED";
  const canMap = paths.length > 0 && available.length > 0;
  const complete =
    !!tests.length &&
    tests.length <= available.length &&
    mapped.length > 0 &&
    mapped.length <= 25 &&
    valid(title, 200) &&
    workflow.length <= 150 &&
    /^[A-Z]{2,12}-[0-9]{1,6}$/.test(key) &&
    /^\.github\/workflows\/[\w.-]+\.ya?ml$/.test(workflow);
  const toggle = (items: string[], v: string) =>
    items.includes(v) ? items.filter((t) => t !== v) : [...items, v];
  function clear() {
    select([]);
    link([]);
    go(0);
  }
  async function exportReview(kind: "html" | "json") {
    warn("");
    try {
      const scope = await comparison(data.repo, before.id, after.id, paths);
      if (kind === "json") exportPacket(scope);
      else exportFile(scope);
    } catch {
      warn(
        "The comparison could not be verified. Open the local dashboard on loopback and retry.",
      );
    }
  }
  function exportFile(scope: Awaited<ReturnType<typeof comparison>>) {
    const summary = JSON.stringify(
      {
        repository: data.repo,
        comparisonDigest: scope.digest,
        changed: paths,
        checksAvailable: available.length,
        checksSelected: tests.length,
        missingOutsideRequirement: omitted,
        base: before.id,
        head: after.id,
        requirement: { key, title, workflow, paths: mapped },
        decision,
        outcomes,
        unmapped: uncovered,
        otherFailures: outside,
      },
      null,
      2,
    );
    const diff = pair!.files
      .map((f) => f.patch || f.path + " · patch omitted")
      .join("\n");
    const content =
      '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;; style-src &#39;unsafe-inline&#39;"><title>Release investigation</title><style>body{margin:6% auto;width:min(90%,860px);font:16px/1.6 system-ui;color:#132c40}pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:18px;background:#f0f6f8}h1{color:#006760}</style><main><h1>' +
      decision +
      "</h1><p>Local project evidence · Execution identity unverified. Reproduce from the same repository and original reports.</p><h2>Assessment</h2><pre>" +
      escape(summary) +
      "</pre><h2>Source changes</h2><pre>" +
      escape(diff) +
      "</pre><h2>Recorded JUnit outcomes</h2><pre>" +
      escape(JSON.stringify(after.tests, null, 2)) +
      "</pre><h2>Repeat</h2>" +
      (example
        ? "<p>From the Release Intelligence checkout, recreate the example and its tests with the Java toolchain available. To inspect the exported packet, save review.json alongside this report.</p><pre>.venv/bin/python -m assurance.field library\n./ri analyze --packet review.json --enforce</pre>"
        : "<p>Check out the inspected revision in a disposable copy and regenerate its JUnit evidence. Compare the new results with this report. To check the exported packet against the Git revisions use the installed launcher from the repository.</p><pre>ri analyze --packet review.json --base " +
          before.id +
          " --head " +
          after.id +
          " --enforce</pre>") +
      "<p>Enforced reviews exit 1 for a blocked change, 2 for invalid input and 3 for unverified execution.</p></main></html>";
    download("investigation.html", content, "text/html;charset=utf-8");
  }
  function exportPacket(scope: Awaited<ReturnType<typeof comparison>>) {
    const report = junit(after.tests);
    if (new TextEncoder().encode(report).length > 256000) {
      warn(
        "The reconstructed JUnit report exceeds 256 KB. Use a smaller report or download the full HTML review.",
      );
      return;
    }
    const packet = {
      schema,
      comparison: scope,
      revision: after.id,
      changed: paths,
      report,
      policy: {
        repo: data.repo,
        workflow,
        dependencies: [],
        requirements: [
          { key, title, severity: "Critical", paths: mapped, tests },
        ],
      },
    };
    const body = JSON.stringify(packet, null, 2);
    if (new TextEncoder().encode(body).length > 6_000_000) {
      warn(
        "The review exceeds the 6 MB packet limit. Download the HTML report instead.",
      );
      return;
    }
    download("review.json", body, "application/json");
  }
  return (
    <section className="ix-panel">
      <div className="ix-row">
        <div className="ix-label">
          Step {step + 1} of 3 ·{" "}
          {example ? "Maven example" : "Private snapshot"}
        </div>
        <strong>{data.repo}</strong>
      </div>
      {!step ? (
        <>
          <h2>Compare revisions</h2>
          <div className="ix-grid">
            {[before, after].map((r, i) => (
              <label key={i}>
                {i === 0 ? "Base revision" : "Head revision"}
                <select
                  value={i === 0 ? left : right}
                  onChange={(e) => {
                    clear();
                    (i === 0 ? base : head)(Number(e.target.value));
                  }}
                >
                  {data.revisions.map((rev, k) => (
                    <option key={rev.id} value={k}>
                      {rev.name} · {rev.id.slice(0, 8)}
                    </option>
                  ))}
                </select>
                <small>{Object.keys(r.tests).length} test outcomes</small>
              </label>
            ))}
          </div>
          {!pair ? (
            <p role="alert">Choose two different commits.</p>
          ) : paths.length === 0 ? (
            <p>Identical file trees. No changes to map.</p>
          ) : (
            <>
              {pair.files.map((f) => (
                <details key={f.path}>
                  <summary>
                    {f.path} ·{" "}
                    {f.added === null
                      ? "Binary"
                      : "+" + f.added + " −" + f.removed}
                  </summary>
                  <pre tabIndex={0}>
                    {f.patch || "No source patch included."}
                  </pre>
                </details>
              ))}
              {available.length > 0 ? (
                <div className="ix-actions">
                  <button onClick={() => go(1)}>
                    Map a requirement <ArrowRight />
                  </button>
                </div>
              ) : (
                <p>
                  To review checks, include at least one JUnit report in the
                  snapshot.
                </p>
              )}
            </>
          )}
        </>
      ) : step === 1 ? (
        <>
          <h2>What must this change preserve?</h2>
          <p>
            Choose source paths and required tests. Missing tests and unmapped
            paths block the review.
          </p>
          <div className="ix-grid">
            <label>
              Requirement ID
              <input
                value={key}
                placeholder="LOAN-14"
                onChange={(e) => assign(e.target.value)}
              />
            </label>
            <label>
              Requirement title
              <input value={title} onChange={(e) => rename(e.target.value)} />
            </label>
          </div>
          <label>
            Workflow identifier
            <input
              value={workflow}
              onChange={(e) => setWorkflow(e.target.value)}
            />
          </label>
          <h3>Changed paths</h3>
          {paths.map((v) => (
            <label key={v} className="ix-check">
              <input
                type="checkbox"
                checked={mapped.includes(v)}
                onChange={() => link(toggle(mapped, v))}
              />
              {v}
            </label>
          ))}
          <TestPicker
            available={available}
            selected={selected}
            results={after.tests}
            onChange={select}
          />
          <small>
            Use an ID such as LOAN-14, a title and a workflow path. Select 1–25
            paths and at least one check.
          </small>
          <div className="ix-actions">
            <button className="ix-chip" onClick={() => go(0)}>
              Back
            </button>
            <button disabled={!complete || !canMap} onClick={() => go(2)}>
              Review evidence
            </button>
          </div>
        </>
      ) : (
        <>
          <h2>{decision}</h2>
          <p>
            {key} · {title}. These are imported observations. Execution identity
            remains unverified.
          </p>
          <div className="ix-result">
            <strong>
              {tests.length} of {available.length} selected · {bad.length}{" "}
              unresolved
            </strong>
            <span>
              {before.name} · {before.id.slice(0, 12)} → {after.name} ·{" "}
              {after.id.slice(0, 12)}
            </span>
            {omitted.length > 0 && (
              <span>
                {omitted.length} missing checks outside this requirement. Edit
                the map to include them.
              </span>
            )}
          </div>
          <Outcomes
            rows={[...bad, ...outcomes.filter((v) => v.outcome === "passed")]}
          />
          {uncovered.map((v) => (
            <p key={v}>Unmapped · {v}</p>
          ))}
          {outside.length > 0 && (
            <>
              <h3>Outside requirement · {outside.length}</h3>
              <Outcomes
                rows={outside.map(([id, outcome]) => ({ id, outcome }))}
              />
            </>
          )}
          <div className="ix-actions">
            <button className="ix-chip" onClick={() => go(1)}>
              Edit map
            </button>
            <button onClick={() => void exportReview("html")}>
              Download report <Download />
            </button>
            <button
              disabled={!Object.keys(after.tests).length}
              onClick={() => void exportReview("json")}
            >
              Export CLI packet
            </button>
          </div>
          {exportError && <p role="alert">{exportError}</p>}
          <p>
            Review your files before sharing. The report includes any source
            patches in this comparison.
          </p>
        </>
      )}
    </section>
  );
}

const sample = read(JSON.stringify(library));

export function Project() {
  const [project, set] = useState<Snapshot>(sample),
    [generation, bump] = useState(0),
    [error, warn] = useState("");
  function load(next: Snapshot) {
    set(next);
    bump((n) => n + 1);
    warn("");
  }
  return (
    <>
      <section className="ix-panel">
        <div className="ix-label">Local import · No upload</div>
        <h2>Bring a Java, Python or TypeScript project</h2>
        <p>
          Start with the library example or use the installed launcher from your
          repository. Name two to six branches, tags or commit IDs. Add a JUnit
          file for each tested revision.
        </p>
        <details>
          <summary>Prepare a project snapshot</summary>
          <pre tabIndex={0}>
            ri onboard --name example/library --ref main --ref HEAD --junit HEAD
            target/surefire-reports/TEST-library.LoanTest.xml --include-patch
          </pre>
          <p>
            Use the full path to the ri launcher if needed. Only add
            --include-patch when the resulting private file can contain source.
            The wizard reads the generated JSON locally and clears it on
            navigation.
          </p>
        </details>
        <div className="ix-actions">
          <label>
            Open project JSON
            <input
              type="file"
              accept=".json"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                try {
                  if (file.size > 4000000) throw Error();
                  load(read(await file.text()));
                } catch {
                  warn(
                    "Could not validate this snapshot. Use a project file up to 4 MB from ri onboard with at most 3,000 checks per revision.",
                  );
                }
              }}
            />
          </label>
          <button className="ix-chip" onClick={() => load(sample)}>
            Reset to example
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
      </section>
      <Wizard key={generation} data={project} example={project === sample} />
    </>
  );
}
