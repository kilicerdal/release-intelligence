import type { Evidence, Inventory } from "./types";
import { CircleCheck, ShieldAlert, TriangleAlert } from "lucide-react";
import s from "./intake.module.css";

export function Tests({ tests }: { tests: Inventory }) {
  return (
    <ul
      className={s.tests}
      tabIndex={Object.keys(tests).length > 6 ? 0 : undefined}
      aria-label="Reported test results"
    >
      {Object.entries(tests).map(([id, state]) => (
        <li key={id}>
          <code>{id}</code>
          <b
            className={
              state === "passed" ? s.good : state === "skipped" ? s.warn : s.bad
            }
          >
            {state}
          </b>
        </li>
      ))}
    </ul>
  );
}

export function EvidencePanel({ data }: { data: Evidence }) {
  const tests = Object.values(data.tests);
  const passed = tests.filter((t) => t === "passed").length;
  return (
    <section className={s.panel}>
      <p className={s.kicker}>Mapping results</p>
      <h2>
        {passed} of {tests.length} checks passed
      </h2>
      <p className={s.copy}>
        {data.policy.repo} · {data.revision}
      </p>
      {data.github && (
        <p>
          PR #{data.github.pr} · Run {data.github.run} · Attempt{" "}
          {data.github.attempt} · {data.github.conclusion}
        </p>
      )}
      {data.hard.length > 0 && (
        <ul className={s.errors}>
          {data.hard.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
      <div className={s.links}>
        {data.rows.map((row) => (
          <details className={s.row} key={row.key}>
            <summary>
              <span>
                <b>{row.key}</b> · {row.severity}
                <strong>{row.title}</strong>
              </span>
              <span
                className={
                  row.status === "Passed"
                    ? s.good
                    : row.status === "Risk"
                      ? s.warn
                      : s.bad
                }
              >
                {row.status === "Passed" ? (
                  <CircleCheck />
                ) : row.status === "Risk" ? (
                  <TriangleAlert />
                ) : (
                  <ShieldAlert />
                )}
                {row.status}
              </span>
            </summary>
            <p className={s.copy}>{row.affected.join(", ")}</p>
            <Tests tests={row.states} />
          </details>
        ))}
      </div>
      <details className={s.detail}>
        <summary>Full inventory and evidence fingerprints</summary>
        <dl className={s.digests}>
          <dt>Requirements map</dt>
          <dd>{data.mapDigest}</dd>
          <dt>JUnit XML</dt>
          <dd>{data.reportDigest}</dd>
          {data.github && (
            <>
              <dt>GitHub archive</dt>
              <dd>{data.github.archive}</dd>
            </>
          )}
        </dl>
        <Tests tests={data.tests} />
      </details>
    </section>
  );
}
