import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CircleMinus,
  Clipboard,
  TriangleAlert,
} from "lucide-react";
import { request } from "../release";
import { Batch, Grade, Report, Trial, differs, nameOf, url } from "./record";

function finding(row: Trial) {
  const faults = Object.keys(row.failures);
  const credit = row.grades.filter((g) => g.credited);
  const same = new Set(row.grades.map((g) => g.selection)).size === 1;
  const start = same
    ? row.grades[0].selection
      ? "The methods agree on the pick. "
      : "All three methods abstained. "
    : "The methods chose different tests. ";
  if (!faults.length)
    return start + "No recorded assertion failed on this change.";
  if (faults.every((test) => !row.available[test]))
    return "Every failing test was missing from the offered inventory. No method could earn credit here.";
  if (!credit.length)
    return (
      start +
      "None earned credit. Failures appeared in " +
      faults.join(", ") +
      "."
    );
  if (credit.length === 1)
    return (
      start +
      "Only " +
      nameOf(credit[0].method) +
      " earned credit with “" +
      credit[0].selection +
      "”."
    );
  return start + credit.length + " of 3 earned credit.";
}

function interpretation(row: Trial) {
  const selected = new Set(row.grades.map((g) => g.selection));
  const missed = Object.keys(row.failures).filter(
    (k) => k in row.available && !selected.has(k),
  );
  const weak = row.grades.find((g) => !g.credited && g.failed_fields?.length);
  if (weak)
    return (
      nameOf(weak.method) +
      " proposed a failing test, “" +
      weak.selection +
      "”. Its citation did not support that pick, so the study withheld credit."
    );
  if (missed.length && !row.grades.some((g) => g.credited))
    return (
      "The offered test “" +
      missed[0] +
      "” failed on " +
      row.failures[missed[0]].join(", ") +
      ". None of the three methods selected it."
    );
  const hit = row.grades.find((g) => g.credited);
  const other = row.grades.find((g) => g.state === "Accepted" && !g.credited);
  if (hit && other)
    return (
      "“" +
      hit.selection +
      "” exposed a problem with " +
      hit.failed_fields?.join(", ") +
      ". The checks in “" +
      other.selection +
      "” passed, so that test missed the fault."
    );
  if (selected.size === 1 && differs(row))
    return "The picks agree. The difference is in their supporting evidence or validation status.";
  return null;
}

function Pick({
  row,
  grade: g,
  manual = false,
}: {
  row: Trial;
  grade: Grade;
  manual?: boolean;
}) {
  const probe = g.selection && row.available[g.selection];
  const rejected = g.state !== "Accepted" && g.state !== "Abstained";
  const Badge = g.credited
    ? CheckCircle2
    : rejected
      ? TriangleAlert
      : CircleMinus;
  const source =
    g.line == null
      ? g.selection
        ? "Priority only"
        : "No test selected"
      : "Line " +
        g.line +
        (g.matches.length
          ? " · " + g.matches.join(", ")
          : row.lines[g.line - 1]
            ? " · no matching term"
            : " · outside the change");
  return (
    <div
      className="arena-card arena-pick"
      data-tone={g.credited ? "success" : rejected ? "warning" : "neutral"}
    >
      <div className="arena-line">
        <h3>{nameOf(g.method)}</h3>
        {manual ? <span>Manual</span> : null}
      </div>
      <strong className="arena-state">
        <Badge aria-hidden />
        {g.credited
          ? "Discovery"
          : g.state === "Accepted"
            ? "No failure"
            : g.state}
      </strong>
      <div className="arena-selection">
        <code>{g.selection ?? "abstain"}</code> {probe && probe.requirement}
      </div>
      <p>
        {probe
          ? probe.test
          : g.selection
            ? "This test was unavailable."
            : "This slot was left unused."}
      </p>
      <div className="arena-cite">
        <span>{source}</span>
        <b>
          {g.failed_fields == null
            ? "No scored execution"
            : g.failed_fields.length
              ? "Failed " + g.failed_fields.join(", ")
              : "All checked fields passed"}
        </b>
        {rejected && (
          <span>
            No credit
            {g.failed_fields?.length ? " despite exposing the fault" : ""}.
          </span>
        )}
      </div>
    </div>
  );
}

function Manual({
  batch,
  row,
  products,
}: {
  batch: Batch;
  row: Trial;
  products: string[];
}) {
  const [product, setProduct] = useState(products[0]);
  const [raw, setRaw] = useState("");
  const [entries, setEntries] = useState<Grade[]>([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  async function validate() {
    setBusy(true);
    setNotice("Checking the citation and revision…");
    try {
      const grade = await request<Grade>("arena/compare", {
        batch,
        case: row.id,
        raw,
        product,
      });
      setEntries((prev) => [
        ...prev.filter((g) => g.method !== grade.method),
        grade,
      ]);
      setNotice(
        "Added " + product + " for this case only. " + grade.state + ".",
      );
      setRaw("");
    } catch (err) {
      setNotice(
        err instanceof Error ? err.message : "Unable to verify this response.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(row.prompt);
      setNotice("Copied the synthetic prompt.");
    } catch {
      setNotice("Select the prompt text to copy it manually.");
    }
  }
  return (
    <details className="arena-card arena-manual">
      <summary>Add a manual AI response</summary>
      <p>
        Use this synthetic prompt with a tool you already have. The arena makes
        no provider calls. Paste only the JSON reply. Raw text goes to the local
        validator and is never saved.
      </p>
      <div className="arena-paste">
        <div>
          <label htmlFor="arenaPrompt">Study prompt</label>
          <textarea
            readOnly
            spellCheck={false}
            id="arenaPrompt"
            value={row.prompt}
          />
          <button className="arena-light" onClick={copy}>
            <Clipboard aria-hidden /> Copy prompt
          </button>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void validate();
          }}
        >
          <label>
            Product label
            <select
              disabled={busy}
              value={product}
              onChange={(e) => {
                setProduct(e.target.value);
                setNotice("");
              }}
            >
              {products.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </label>
          <label>
            JSON reply
            <textarea
              value={raw}
              autoComplete="off"
              spellCheck={false}
              required
              disabled={busy}
              maxLength={4096}
              placeholder={'{"test":"abstain","line":0,"revision":"…"}'}
              onChange={(e) => {
                setRaw(e.target.value);
                setNotice("");
              }}
            />
          </label>
          <button disabled={busy || !raw.trim()}>
            {entries.some((g) => g.method === product)
              ? "Replace comparison"
              : "Validate and compare"}
          </button>
        </form>
      </div>
      <p role="status">{notice}</p>
      <p>
        Manual labels are unverified and excluded from study totals. Switching
        cases or views clears entries.
      </p>
      {entries.length > 0 && (
        <>
          <div className="arena-picks">
            {entries.map((g) => (
              <Pick key={g.method} grade={g} row={row} manual />
            ))}
          </div>
          <button
            className="arena-light"
            disabled={busy}
            onClick={() => {
              setEntries([]);
              setNotice("Cleared the manual comparisons.");
            }}
          >
            Clear comparisons
          </button>
        </>
      )}
    </details>
  );
}

export function Compare({
  data,
  batch,
  row,
}: {
  data: Report;
  batch: Batch;
  row: Trial;
}) {
  const rows = data.batches[batch];
  const different = rows.filter(differs);
  const failures = Object.keys(row.failures);
  const next = different.find((r) => r.id > row.id) ?? different[0];
  const jump = (id: number) => {
    location.hash = url(batch, id);
  };
  return (
    <>
      <div className="arena-filter">
        <div className="arena-choices">
          <label>
            Study
            <select
              value={batch}
              onChange={(e) => {
                location.hash = url(
                  e.target.value as Batch,
                  e.target.value === "v4" ? 8 : 1,
                );
              }}
            >
              <option value="v4">v4 · Original 28</option>
              <option value="4.2-A">4.2-A · New 12</option>
            </select>
          </label>
          <label>
            Case
            <select
              value={row.id}
              onChange={(e) => jump(Number(e.target.value))}
            >
              {rows.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id} of {rows.length}
                </option>
              ))}
            </select>
          </label>
          <button
            className="arena-light"
            aria-label="Previous case"
            disabled={row.id === 1}
            onClick={() => jump(row.id - 1)}
          >
            <ArrowLeft aria-hidden />
          </button>
          <button
            className="arena-light"
            aria-label="Next case"
            disabled={row.id === rows.length}
            onClick={() => jump(row.id + 1)}
          >
            <ArrowRight aria-hidden />
          </button>
        </div>
        {next && (
          <button className="arena-light" onClick={() => jump(next.id)}>
            Next disagreement <ArrowRight aria-hidden />
          </button>
        )}
      </div>
      <div className="arena-case arena-card">
        <div aria-live="polite" aria-atomic="true">
          <div className="arena-kicker">
            {batch} · Case {row.id}
          </div>
          <h2>
            {failures.length ? "A fault surfaced" : "No observed failure"}
          </h2>
          <p>{finding(row)}</p>
        </div>
        <ol aria-label="Numbered change">
          {row.lines.map((line, i) => (
            <li key={line}>
              <span>{i + 1}</span>
              <code>{line}</code>
            </li>
          ))}
        </ol>
      </div>
      <div className="arena-picks">
        {row.grades.map((g) => (
          <Pick key={g.method} row={row} grade={g} />
        ))}
      </div>
      <div className="arena-note">
        <p>
          {interpretation(row) ??
            "Credit requires an accepted pick and a failing assertion. Models cite a line with a matching test term. Rules may rely on priority."}
        </p>
        {batch === "v4" && [2, 16, 27].includes(row.id) && (
          <a href="/lab#study">
            A later fixture correction affected this case. Inspect the replay{" "}
            <ArrowRight aria-hidden />
          </a>
        )}
      </div>
      <details className="arena-card" key={row.revision}>
        <summary>
          Test inventory and failure evidence ·{" "}
          {Object.keys(row.available).length} offered
        </summary>
        <p>
          Credit requires an accepted pick and a failing assertion. Models cite
          a line with a matching test term. Rules may rely on priority. Failures
          outside the offered tests cannot earn credit.
        </p>
        <dl className="arena-evidence">
          {[...new Set([...Object.keys(row.available), ...failures])].map(
            (k) => (
              <div key={k}>
                <dt>
                  <code>{k}</code>
                </dt>
                <dd>{row.available[k]?.test ?? "Unavailable in this case"}</dd>
                <dd>
                  {row.failures[k]
                    ? "Failed " + row.failures[k].join(", ")
                    : "Passed"}
                </dd>
              </div>
            ),
          )}
        </dl>
        <p>
          Revision <code>{row.revision}</code>
        </p>
      </details>
      <Manual
        key={batch + "/" + row.id}
        row={row}
        batch={batch}
        products={data.products}
      />
      <div className="arena-note">
        <p>
          {different.length} of {rows.length} cases differ on test, line or
          validation state. These are recorded results from synthetic cases.
        </p>
        <a href="#history">
          Review study totals <ArrowRight aria-hidden />
        </a>
      </div>
    </>
  );
}
