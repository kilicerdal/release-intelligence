import { useState } from "react";
const PAGE_SIZE = 100;
export function TestPicker({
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

export function Outcomes({
  rows,
}: {
  rows: { id: string; outcome: string }[];
}) {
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
