"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  FileCode2,
  FileUp,
  FlaskConical,
  GitBranch,
  LockKeyhole,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import harbor from "../../evaluation/intake/harbor.json";
import upstream from "../../evaluation/intake/upstream.json";
import { request, usePageTitle } from "../release";
import { Integrity } from "./Integrity";
import { blank, Mapping } from "./Mapping";
import { EvidencePanel, Tests } from "./Evidence";
import { Review } from "./Review";
import {
  readFile,
  type Busy,
  type Packet,
  type Evidence,
  type Inventory,
  type Ticket,
} from "./types";
import s from "./intake.module.css";

const choices = [
  {
    title: "Harbor checkout",
    icon: FlaskConical,
    note: "Practice a blocked release with one skipped advisory check and a dependency.",
    badge: "Synthetic · 3 checks",
  },
  {
    title: "Python jsonschema",
    icon: FileCode2,
    note: "Review installed upstream tests with an illustrative two-file change.",
    badge: "Real local run · 41 checks",
  },
  {
    title: "Your JUnit XML",
    icon: FileUp,
    note: "Use a small UTF-8 report and your own requirements map.",
    badge: "Private · up to 256 KB",
  },
];
const steps = ["Source", "Mapping", "Evidence", "Review"];
const empty: Packet = {
  policy: {
    repo: "",
    workflow: ".github/workflows/ci.yml",
    dependencies: [],
    requirements: [blank],
  },
  changed: [],
  revision: "",
  report: "",
};

export function Intake() {
  const [integrity, openIntegrity] = useState(false);
  usePageTitle(integrity ? "Evidence integrity" : "Evidence intake");
  const [source, setSource] = useState(0);
  const [step, setStep] = useState(0);
  const [packet, store] = useState<Packet>(harbor);
  const [tests, inspect] = useState<Inventory>();
  const [preview, setPreview] = useState<Evidence>();
  const [ticket, setTicket] = useState<Ticket>();
  // Keep the initial form inert until the URL's step or ticket is restored.
  const [busy, setBusy] = useState(true);
  const [error, warn] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const alert = useRef<HTMLDivElement>(null);
  const run: Busy = async (op) => {
    warn("");
    setBusy(true);
    try {
      await op();
    } catch (e) {
      warn(e instanceof Error ? e.message : "Could not load evidence.");
    } finally {
      setBusy(false);
    }
  };
  function change(value: Packet) {
    store(value);
    setPreview(undefined);
    warn("");
    if (value.report !== packet.report) inspect(undefined);
  }
  function enterStep(index: number, url: string) {
    setStep(index);
    history.replaceState(null, "", url);
    // The heading stays mounted. Deferring focus can steal the next field's first edit.
    heading.current?.focus();
  }
  function show(t: Ticket) {
    setTicket(t);
    enterStep(3, "/intake?ticket=" + t.id + "#review");
  }
  function navigate(index: number) {
    warn("");
    enterStep(index, "/intake#" + steps[index].toLowerCase());
  }
  useEffect(() => {
    const id = new URLSearchParams(location.search).get("ticket");
    if (id) {
      setStep(3);
      run(async () => {
        if (!/^[0-9a-f-]{36}$/.test(id)) throw Error("Check the review link.");
        show(await request<Ticket>("intake/" + id));
      });
      return;
    }
    const onHash = () => {
      openIntegrity(location.hash === "#integrity");
      const index = steps.findIndex(
        (name) => name.toLowerCase() === location.hash.slice(1),
      );
      setStep(index < 0 ? 0 : index);
    };
    onHash();
    setBusy(false);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => {
    if (error) alert.current?.focus();
  }, [error]);
  useEffect(() => {
    if (!ticket || ticket.historical) return;
    const next = [
      ...ticket.linkedExpiries,
      ...Object.values(ticket.risks).map((r) => r.until!),
    ]
      .map((iso) => Date.parse(iso) - Date.parse(ticket.at))
      .filter((ms) => ms > 0);
    if (!next.length) return;
    const timer = setTimeout(
      () =>
        run(async () =>
          setTicket(await request<Ticket>("intake/" + ticket.id)),
        ),
      Math.min(...next) + 100,
    );
    return () => clearTimeout(timer);
  }, [ticket]);
  function scan() {
    run(async () => {
      inspect(
        await request<Inventory>("intake/inventory", { report: packet.report }),
      );
      navigate(1);
    });
  }
  function analyze() {
    run(async () => {
      setPreview(await request<Evidence>("intake/preview", packet));
      navigate(2);
    });
  }
  if (integrity && !ticket) return <Integrity />;
  return (
    <main className={s.main} data-intake={steps[step].toLowerCase()}>
      <div className={s.heading}>
        <div>
          <p className={s.kicker}>
            <GitBranch />
            Release review
          </p>
          <h1 tabIndex={-1} ref={heading}>
            Evidence intake
          </h1>
          <p className={s.intro}>
            Connect a change to its required tests, then collect two independent
            decisions.
          </p>
        </div>
        {ticket ? (
          <a href="/intake#source">
            <RefreshCw />
            New intake
          </a>
        ) : (
          <span className={s.local}>
            <LockKeyhole />
            Local workspace
          </span>
        )}
      </div>
      <nav aria-label="Evidence intake steps" className={s.steps}>
        {steps.map((name, index) => (
          <button
            key={name}
            disabled={busy || !!ticket}
            aria-current={step === index ? "step" : undefined}
            onClick={() => navigate(index)}
          >
            <span>0{index + 1}</span>
            {name}
          </button>
        ))}
      </nav>
      {error && (
        <div className={s.error} role="alert" ref={alert} tabIndex={-1}>
          {error}
          {step === 0 && (
            <a href="#integrity">
              Explore evidence checks <ArrowRight />
            </a>
          )}
        </div>
      )}
      <fieldset
        className={s.body}
        disabled={busy}
        aria-busy={busy}
        aria-label={steps[step]}
      >
        {step === 0 && (
          <div className={s.split}>
            <section className={s.panel}>
              <p className={s.kicker}>Step one</p>
              <h2>Choose a starting point</h2>
              <div className={s.choices}>
                {choices.map((c, i) => (
                  <button
                    className={s.choice}
                    key={c.title}
                    aria-pressed={source === i}
                    onClick={() => {
                      if (source === i) return;
                      setSource(i);
                      change([harbor, upstream, empty][i]);
                    }}
                  >
                    <c.icon />
                    <span>
                      <strong>{c.title}</strong>
                      <span>{c.note}</span>
                      <small>{c.badge}</small>
                    </span>
                    {source === i && <CheckCircle2 />}
                  </button>
                ))}
              </div>
              {source === 2 && (
                <label>
                  JUnit report
                  <input
                    type="file"
                    accept=".xml,application/xml,text/xml"
                    onChange={(e) => {
                      const file = e.currentTarget.files?.[0];
                      e.currentTarget.value = "";
                      change({ ...packet, report: "" });
                      if (file)
                        run(async () =>
                          change({
                            ...packet,
                            report: await readFile(file, 256000),
                          }),
                        );
                    }}
                  />{" "}
                  {packet.report && (
                    <span>
                      XML loaded in memory. Select Continue to validate it.
                    </span>
                  )}
                </label>
              )}
              <div className={s.actions}>
                <button disabled={!packet.report} onClick={scan}>
                  Continue to mapping
                  <ArrowRight />
                </button>
              </div>
            </section>
            <aside className={s.stack}>
              <section className={s.feature}>
                <p className={s.kicker}>What stays local</p>
                <h2>Review without publishing</h2>
                <ol>
                  {[
                    [
                      "Inspect",
                      "The local API checks the report and drops logs and failure messages.",
                    ],
                    [
                      "Map",
                      "Declare paths, requirements and exact test IDs before assessing the change.",
                    ],
                    [
                      "Decide",
                      "Save a private review only when you choose to. No action writes to GitHub.",
                    ],
                  ].map(([title, copy], i) => (
                    <li key={title}>
                      <b>0{i + 1}</b>
                      <div>
                        <strong>{title}</strong>
                        <p>{copy}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              </section>
              <section className={s.panel}>
                <h2>Before you begin</h2>
                <p className={s.copy}>
                  Remove secrets and personal data from reports. Test IDs,
                  paths, reviewer aliases and notes remain in any saved review.
                </p>
                <p className={s.copy}>
                  This workflow checks declared results. It cannot verify how a
                  local file was produced.
                </p>
                <a href="#integrity">
                  <ShieldCheck />
                  Evidence integrity
                  <ArrowRight />
                </a>
              </section>
            </aside>
          </div>
        )}
        {step === 1 && (
          <div className={s.split}>
            <div className={s.stack}>
              <Mapping packet={packet} update={change} run={run} />
              <div className={s.actions}>
                <button className={s.secondary} onClick={() => navigate(0)}>
                  <ArrowLeft />
                  Source
                </button>
                <button disabled={!packet.report} onClick={analyze}>
                  Check evidence
                  <ArrowRight />
                </button>
              </div>
            </div>
            <aside className={s.stack}>
              <section className={s.panel}>
                <p className={s.kicker}>Report inventory</p>
                <h2>{choices[source].title}</h2>
                <p className={s.copy}>
                  Compare test IDs with your planned coverage. A passing name
                  alone cannot prove an assertion ran.
                </p>
                {tests ? (
                  <Tests tests={tests} />
                ) : (
                  <button
                    className={s.secondary}
                    disabled={!packet.report}
                    onClick={scan}
                  >
                    Inspect report
                  </button>
                )}
              </section>
            </aside>
          </div>
        )}
        {step === 2 && preview && (
          <div className={s.split}>
            <div className={s.stack}>
              <EvidencePanel data={preview} />
              <div className={s.actions}>
                <button className={s.secondary} onClick={() => navigate(1)}>
                  <ArrowLeft />
                  Edit mapping
                </button>
                <button onClick={() => navigate(3)}>
                  Continue to review
                  <ArrowRight />
                </button>
              </div>
            </div>
            <aside className={s.panel}>
              <p className={s.kicker}>Release policy</p>
              <h2>
                {preview.hard.length
                  ? "Resolve missing or failed evidence"
                  : preview.risks.length
                    ? "Review the skipped checks"
                    : "Collect both approvals"}
              </h2>
              <p className={s.copy}>
                An unmapped file, missing case, failure or error blocks
                approval. Only a skipped advisory check can receive time-limited
                acceptance.
              </p>
              {preview.policy.dependencies.map((d) => (
                <p className={s.notice} key={d}>
                  Engineering must confirm {d}.
                </p>
              ))}
            </aside>
          </div>
        )}
        {step === 3 && ticket && (
          <Review ticket={ticket} run={run} show={show} />
        )}
        {step === 3 && preview && !ticket && (
          <div className={s.split}>
            <section className={s.panel}>
              <p className={s.kicker}>Ready to record</p>
              <h2>Start a private journal</h2>
              <p className={s.copy}>
                Store this map, the test IDs, outcomes and evidence fingerprints
                in local PostgreSQL. The raw XML stays out of the database.
              </p>
              <p className={s.copy}>
                QA and engineering must use distinct names. The default local
                mode simulates these roles. Account mode requires provisioned
                reviewers.
              </p>
              <div className={s.actions}>
                <button className={s.secondary} onClick={() => navigate(2)}>
                  <ArrowLeft />
                  Evidence
                </button>
                <button
                  onClick={() =>
                    run(async () =>
                      show(await request<Ticket>("intake/open", packet)),
                    )
                  }
                >
                  Save private review
                  <LockKeyhole />
                </button>
              </div>
            </section>
            <EvidencePanel data={preview} />
          </div>
        )}
        {step >= 2 && !ticket && !preview && !busy && (
          <section className={s.panel}>
            <h2>Start with a validated report</h2>
            <p className={s.copy}>
              Choose a source, confirm your map and check the evidence before
              saving a decision.
            </p>
            <button onClick={() => navigate(0)}>
              Choose source
              <ArrowRight />
            </button>
          </section>
        )}
      </fieldset>
      <p role="status" className={s.progress}>
        {busy ? "Checking local evidence…" : ""}
      </p>
    </main>
  );
}
