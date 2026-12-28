import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  CircleCheck,
  CircleX,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { request } from "../release";
import s from "./intake.module.css";
import i from "./integrity.module.css";

type Check = {
  kind: "JUnit" | "PNG" | "Trace";
  title: string;
  expected: boolean;
  accepted: boolean;
  preview: string;
  reason: string;
  why: string;
  action: string;
};

export function Integrity() {
  const [checks, setChecks] = useState<Check[]>([]);
  const [selected, select] = useState(0);
  const [attempt, retry] = useState(0);
  const [error, warn] = useState("");
  const details = useRef<HTMLElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, []);
  useEffect(() => {
    let active = true;
    request<Check[]>("intake/integrity")
      .then((rows) => {
        if (!active) return;
        if (!Array.isArray(rows) || rows.length !== 9)
          throw Error("Incomplete integrity check results.");
        const mismatch = rows.findIndex((r) => r.accepted !== r.expected);
        if (mismatch >= 0) select(mismatch);
        setChecks(rows);
      })
      .catch((e) => {
        if (active) warn(e.message);
      });
    return () => {
      active = false;
    };
  }, [attempt]);
  const row = checks[selected];
  const rejected = checks.filter((c) => !c.accepted).length;
  const unexpected = checks.filter((c) => c.expected !== c.accepted).length;
  return (
    <main data-intake={row ? "integrity" : "checking"} className={s.main}>
      <div className={s.heading}>
        <div>
          <p className={s.kicker}>
            <ShieldCheck />
            Evidence intake
          </p>
          <h1 tabIndex={-1} ref={heading}>
            Evidence integrity
          </h1>
          <p className={s.intro}>
            See why a report or attachment can be rejected before review.
          </p>
        </div>
        <a href="#source">
          <ArrowLeft />
          Back to intake
        </a>
      </div>
      <div className={i.summary}>
        <div role="status">
          {row ? (
            <>
              <strong>{checks.length - rejected} accepted</strong>
              <strong>{rejected} rejected</strong>
              <span>
                {unexpected
                  ? unexpected + " unexpected results"
                  : "All results as expected"}
              </span>
            </>
          ) : error ? (
            "Checks unavailable"
          ) : (
            "Running local checks…"
          )}
        </div>
        <button
          className={s.secondary}
          disabled={!row && !error}
          onClick={() => {
            warn("");
            setChecks([]);
            retry((n) => n + 1);
          }}
        >
          <RefreshCw />
          {error ? "Retry" : "Run again"}
        </button>
      </div>
      {error && (
        <div className={s.error} role="alert">
          {error}
        </div>
      )}
      {unexpected > 0 && (
        <div className={s.error} role="alert">
          A check returned an unexpected result. Pause intake and inspect the
          marked samples.
        </div>
      )}
      {row && (
        <div className={i.grid}>
          <section className={s.panel}>
            <h2>Sample results</h2>
            <p className={s.copy}>Select a sample to inspect the evidence.</p>
            {checks.map((item, index) => (
              <button
                key={item.title}
                className={i.item}
                aria-pressed={selected === index}
                onClick={() => {
                  select(index);
                  if (matchMedia("(max-width: 800px)").matches)
                    requestAnimationFrame(() =>
                      details.current?.scrollIntoView({ block: "nearest" }),
                    );
                }}
              >
                <small>{item.kind}</small>
                <span>
                  {item.title}
                  {item.expected !== item.accepted && " · Unexpected"}
                </span>
                {item.accepted ? (
                  <CircleCheck
                    aria-label="Accepted"
                    role="img"
                    className={i.ok}
                  />
                ) : (
                  <CircleX
                    aria-label="Rejected"
                    role="img"
                    className={i.stop}
                  />
                )}
              </button>
            ))}
          </section>
          <section
            ref={details}
            className={s.panel}
            aria-live="polite"
            aria-atomic="true"
          >
            <p className={s.kicker}>
              {row.kind} · {row.title}
            </p>
            <h2>{row.reason}</h2>
            <p className={s.copy}>
              <strong className={row.accepted ? i.ok : i.stop}>
                {row.accepted ? "Accepted" : "Rejected"}
              </strong>{" "}
              · Expected {row.expected ? "acceptance" : "rejection"}
            </p>
            <pre className={i.example}>
              <code>{row.preview}</code>
            </pre>
            <h3 className={i.label}>What the sample contains</h3>
            <p className={s.copy}>{row.why}</p>
            <div className={i.next}>
              <h3 className={i.label}>Next step</h3>
              <p>{row.action}</p>
            </div>
          </section>
        </div>
      )}
      <p className={s.copy}>
        These synthetic samples run through the local validators. They use no
        uploaded files and cannot establish who produced the evidence.
      </p>
    </main>
  );
}
