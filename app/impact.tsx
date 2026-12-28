import { useState } from "react";
import {
  ArrowRight,
  Braces,
  FileCode2,
  Route,
  ChevronRight,
  Check,
  CircleAlert,
  FileSearch,
  ClipboardList,
} from "lucide-react";
import type { Data, Test } from "./assessment";

export function Impact({
  d,
  focus,
  onFocus,
  onTest,
  open,
  code,
}: {
  d: Data;
  focus: string;
  onFocus: (key: string) => void;
  onTest: (t: Test) => void;
  open: (file: string) => void;
  code: () => void;
}) {
  const [scope, filter] = useState(
    d.rows.some((r) => r.key === focus) || !focus ? "changed" : "all",
  );
  const choices = scope === "all" ? d.map : d.rows;
  const row = choices.find((r) => r.key === focus) ?? choices[0];
  const relevant = d.tests.filter((t) =>
    [...row.direct, ...row.failed, ...row.related, ...row.missing].includes(
      t.name,
    ),
  );
  const measured = d.changed?.length && d.tests.some((t) => t.calls);
  const evidence = (t: Test) =>
    row.failed.includes(t.name)
      ? "Failed"
      : row.direct.includes(t.name)
        ? "Direct"
        : row.related.includes(t.name)
          ? "Indirect"
          : "Missing";
  const changed = row.impacted && measured;
  return (
    <div className="impact">
      <section className="chooser">
        <div className="head">
          <h3>Requirements</h3>
          <span className="text-xs text-slate-500">{choices.length} shown</span>
        </div>
        {d.map.length !== d.rows.length && (
          <div className="segments">
            {["changed", "all"].map((s) => (
              <button
                key={s}
                aria-pressed={scope === s}
                onClick={() => {
                  filter(s);
                  if (s === "changed" && !row.impacted) onFocus(d.rows[0].key);
                }}
              >
                {s === "changed" ? "Impacted" : "All journeys"}
              </button>
            ))}
          </div>
        )}
        <div className="inventory">
          {choices.map((r) => (
            <button
              key={r.key}
              className="line"
              onClick={() => onFocus(r.key)}
              aria-pressed={row === r}
            >
              <i
                className={
                  r.covered ? "ok" : r.level === "Failed" ? "bad" : "gap"
                }
              />
              <span className="grow text-left">
                <span>
                  {r.key} · {r.severity}
                </span>
                {r.title}
              </span>
              <ChevronRight />
            </button>
          ))}
        </div>
        <label className="filePicker">
          Behavior
          <select value={row.key} onChange={(e) => onFocus(e.target.value)}>
            {choices.map((r) => (
              <option key={r.key} value={r.key}>
                {r.key} · {r.title}
              </option>
            ))}
          </select>
        </label>
        <div className="guide">
          Only direct passing checks can close a gap. Tests on the same endpoint
          provide supporting context.
        </div>
      </section>
      <section className="path" aria-live="polite">
        <div className="summary">
          <small>
            {row.key} · {row.severity} priority
          </small>
          <div className="flex gap-3 items-center flex-wrap">
            <h2>{row.title}</h2>
            <span className={"pill " + (row.covered ? "green" : "gold")}>
              {row.level}
              {row.level === "Indirect" ? " only" : ""}
            </span>
          </div>
          <p>{row.rule}</p>
        </div>
        <div className="steps">
          <div>
            <Route />
            <span>
              <small>Customer journey</small>
              <b>{row.journey}</b>
            </span>
          </div>
          <div>
            <Braces />
            <span>
              <small>API</small>
              <code>{row.api}</code>
            </span>
          </div>
          <div>
            <FileCode2 />
            <span>
              <small>
                {row.impacted ? "Changed component" : "Outside this change"}
              </small>
              {row.impacted ? (
                <button onClick={code}>
                  {row.component}
                  {changed ? " · L" + d.changed!.join(", ") : ""} <ArrowRight />
                </button>
              ) : (
                <code>{row.component}</code>
              )}
            </span>
          </div>
        </div>
        <div className="explain">
          <FileSearch />
          <p>
            {!d.valid
              ? "This run cannot support a coverage conclusion."
              : row.reason}{" "}
            {row.impacted && measured
              ? d.hits.length +
                " of " +
                d.tests.length +
                " tests executed the changed line."
              : ""}
          </p>
        </div>
        <div className="head">
          <h3>Test evidence</h3>
          <b>
            {row.direct.length} direct{" "}
            {row.direct.length === 1 ? "pass" : "passes"}
          </b>
        </div>
        {relevant.length === 0 && (
          <p className="px-6 pb-4">No relevant test result.</p>
        )}
        {relevant.map((t) => (
          <button key={t.name} onClick={() => onTest(t)} className="line">
            {t.status === "passed" ? (
              <Check className="good" />
            ) : (
              <CircleAlert />
            )}
            <span className="grow text-left">
              {t.name}
              <span className="block text-xs text-slate-500">
                {t.group} · {t.status}
                {changed
                  ? d.hits.includes(t.name)
                    ? " · Line reached"
                    : " · Line not reached"
                  : ""}
              </span>
            </span>
            <span
              className={
                "pill " + (row.direct.includes(t.name) ? "green" : "neutral")
              }
            >
              {d.valid ? evidence(t) : "Unverified"}
            </span>
            <ChevronRight />
          </button>
        ))}
        {row.missing.map((n) => (
          <p key={n} className="px-6 pb-2">
            Missing direct observation · {n}
          </p>
        ))}
        <div className="files px-6 pb-5">
          {["requirements.json", "assessment.json", "test-sources.json"]
            .filter((name) => d.artifacts?.some((a) => a.name === name))
            .map((name) => (
              <button
                className="outlineBtn"
                key={name}
                onClick={() => open(name)}
              >
                <ClipboardList />
                {name}
              </button>
            ))}
        </div>
      </section>
    </div>
  );
}

export function Risks({
  d,
  onTest,
  open,
}: {
  d: Data;
  onTest: (t: Test) => void;
  open: (file: string) => void;
}) {
  return (
    <section className="risks mb-5">
      <div className="head">
        <h3>
          {d.failures.length ? "Failure investigation" : "Review priorities"}
        </h3>
        <b>{d.policy}</b>
      </div>
      {d.findings.map((f, i) => {
        const failure = d.failures.find((t) => t.test === f.subject);
        return (
          <div className="finding" key={i}>
            <span className={"pill " + (f.priority === 0 ? "red" : "gold")}>
              P{f.priority}
            </span>
            <div>
              <h3>
                {failure
                  ? failure.confidence +
                    " · " +
                    failure.category +
                    (failure.origin ? " · " + failure.origin : "")
                  : f.subject}
              </h3>
              <p>{f.detail}</p>
              <p className="next">{f.action}</p>
              <div className="files">
                {failure && (
                  <button
                    className="outlineBtn"
                    onClick={() =>
                      onTest(d.tests.find((t) => t.name === failure.test)!)
                    }
                  >
                    {failure.test} <ChevronRight />
                  </button>
                )}
                {f.sources
                  .filter((name) => d.artifacts?.some((a) => a.name === name))
                  .map((name) => (
                    <button
                      key={name}
                      className="outlineBtn"
                      onClick={() => open(name)}
                    >
                      {name}
                    </button>
                  ))}
              </div>
            </div>
          </div>
        );
      })}
    </section>
  );
}
