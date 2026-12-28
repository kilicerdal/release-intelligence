"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  Activity,
  Download,
  Files,
  FlaskConical,
  ListChecks,
  Timer,
} from "lucide-react";
import { usePageTitle } from "../release";
import report from "../../evaluation/research/report.json";
import study from "../../evaluation/research/registration.json";
import first from "../../evaluation/research/local-1.json";
import second from "../../evaluation/research/local-2.json";
import seal from "../../evaluation/research/seal.json";
import start from "../../evaluation/research/start.json";
import { Decisions } from "./Decisions";
import { Suite } from "./Suite";
import { download } from "./model";
import s from "./research.module.css";

const tabs = [
  {
    id: "judgment",
    label: "Decisions",
    icon: Activity,
    headline: "How much does confidence tell us?",
    lead: "Qwen 27B reported at least 95% confidence on every case. Only four of eight answers matched the evidence. Inspect what happened when we changed one detail at a time.",
  },
  {
    id: "investigation",
    label: "Investigations",
    icon: Files,
    headline: "Did the model open the right trace?",
    lead: "The build and run numbers point to one current trace. Opening it costs one request. A correct guess without opening that trace earns no credit.",
  },
  {
    id: "suite",
    label: "Test coverage",
    icon: ListChecks,
    headline: "Which checks catch the fault?",
    lead: "Twelve regression probes run against ten faulty builds and one repaired control. Inspect a mismatch, then try adding the debit ID assertion.",
  },
  {
    id: "quarantine",
    label: "Quarantine",
    icon: Timer,
    headline: "What slips through during quarantine?",
    lead: "Record a temporary exception, review who owns it and see which faults become invisible. Each test automatically rejoins the plan on its expiry date.",
  },
] as const;

function subscribe(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => window.removeEventListener("hashchange", update);
}

export function Research() {
  const route = useSyncExternalStore(
    subscribe,
    () => location.hash.slice(1),
    () => "",
  );
  const tab = tabs.find((item) => route === item.id) ?? tabs[0];
  const [caseId, choose] = useState("S3");
  const title = useRef<HTMLHeadingElement>(null);
  const last = useRef(tab.id);
  usePageTitle(tab.label + " · Research");
  useEffect(() => {
    if (last.current === tab.id) return;
    last.current = tab.id;
    title.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [tab.id]);
  return (
    <main className={s.main} data-research={tab.id}>
      <div className={s.line}>
        <span className={s.kicker}>
          <FlaskConical aria-hidden /> Northstar research
        </span>
        <button
          type="button"
          className={s.secondary}
          onClick={() =>
            download("northstar-research", {
              study,
              start,
              first,
              second,
              seal,
              report,
            })
          }
        >
          <Download aria-hidden /> Study JSON
        </button>
      </div>
      <nav aria-label="Research views" className={s.tabs}>
        {tabs.map((item) => (
          <a
            key={item.id}
            href={"#" + item.id}
            aria-current={tab.id === item.id ? "page" : undefined}
          >
            <item.icon aria-hidden />
            {item.label}
          </a>
        ))}
      </nav>
      <div className={s.intro}>
        <h1 tabIndex={-1} ref={title}>
          {tab.headline}
        </h1>
        <p>{tab.lead}</p>
      </div>
      {tab.id === "judgment" || tab.id === "investigation" ? (
        <Decisions
          investigation={tab.id === "investigation"}
          caseId={caseId}
          choose={choose}
        />
      ) : (
        <Suite quarantine={tab.id === "quarantine"} />
      )}
      <details className={s.method}>
        <summary>Method and reproducibility</summary>
        <p>
          These local results concern synthetic payments. Two separate
          development cases were excluded. Both installed models received the
          same prompt-only JSON instructions, temperature 0 and seed 42.
          Thinking was disabled on Qwen 3.5. Each request started fresh. The
          carryover condition added a scripted earlier exchange within the
          prompt.
        </p>
        <p>
          The study recorded {report.local.reduce((n, r) => n + r.calls, 0)}{" "}
          generations with Ollama {report.runtime}. Invalid replies count as
          misses. Repeated cases measure sensitivity within this sample. They
          cannot establish production performance or a model ranking. Local
          checksums support replay, without independent timestamp verification.
        </p>
        <p>
          The regression matrix uses the original and partially repaired
          Northstar code plus eight injected faults. It measures detection on
          this set only. Browser experiments never change test files or
          authorize releases.
        </p>
        <p>
          Rebuild the evidence offline with{" "}
          <code>.venv/bin/python -m assurance.research verify</code>. See{" "}
          <code>docs/RESEARCH.md</code> for the evaluation protocol and optional
          manual submissions.
        </p>
        <p>
          Registration SHA-256 · <code>{report.registration}</code>
        </p>
        <p>
          Evidence seal SHA-256 · <code>{report.seal}</code>
        </p>
      </details>
    </main>
  );
}
