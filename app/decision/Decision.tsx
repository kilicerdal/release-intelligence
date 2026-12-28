"use client";

import { useEffect, useRef, useState, type MouseEvent } from "react";
import Link from "next/link";
import {
  DiscardDialog,
  empty,
  resume,
  sessionKey,
  useReviewSession,
} from "./ReviewSession";
import styles from "./session.module.css";
import {
  ArrowRight,
  ArrowLeft,
  ArrowUpRight,
  GitMerge,
  GitBranch,
  ShieldAlert,
  CheckCircle2,
  Play,
  Database as DatabaseIcon,
  FileInput,
  CornerDownRight,
  RotateCcw,
  Presentation as Projector,
  Columns3,
  Calculator,
} from "lucide-react";
import git from "../../evaluation/v10/history/report.json";
import { baseline, replay, type Row } from "./replay";
import { Comparison } from "./Comparison";
import { Database } from "./Database";
import { DownloadReview, ReviewFile } from "./ReviewFile";
import type { Selection } from "./review";
import { Counsel } from "./Counsel";
import { Presentation, chapters } from "./Presentation";
import { candidate, full, trace, repaired, count } from "../incident/model";
import { Top, usd, useRunQuery } from "../release";
import probes from "../../evaluation/v8.0/probes.json";

const steps = ["Overview", "Change", "Assertion", "Impact", "Repair"];
const [wallet, portal, merged] = git.merge.branches.slice(1);
const guard = git.merge.flags.find((row) => row.a && row.b)!.guarded;
const amount = merged.actual;
const excess = amount - trace.original;
function dollars(amount: number) {
  return amount % 100 === 0 ? usd(amount).slice(0, -3) : usd(amount);
}
function credits(values: number[]) {
  return values.map(dollars).join(" + ");
}
function Receipt({ guarded = false }: { guarded?: boolean }) {
  const value = guarded ? guard.actual : amount;
  const receipts = guarded ? guard.receipts : merged.receipts;
  return (
    <div className="dc-receipt">
      <div className="dc-row">
        <span className="dc-kicker">Order {trace.id}</span>
        <span>
          Payment limit <b>{dollars(trace.original)}</b>
        </span>
      </div>
      <div className="dc-credits">
        {receipts.map((r, i) => (
          <div key={r.channel}>
            <div className="dc-row">
              <span>
                {r.channel === "portal" ? "Portal" : "Wallet"} · HTTP {r.status}
              </span>
              <b>{dollars(r.credit)}</b>
            </div>
            <div className="dc-bar" aria-hidden="true">
              <i
                style={{
                  width: (r.credit / amount) * 100 + "%",
                  marginLeft:
                    (i ? (receipts[0].credit / amount) * 100 : 0) + "%",
                }}
              />
            </div>
          </div>
        ))}
      </div>
      <div className="dc-row dc-total">
        <span>Credits posted</span>
        <strong>{dollars(value)}</strong>
      </div>
      <div className="dc-row">
        <b className={guarded ? "dc-good" : "dc-bad"}>
          {guarded ? "Within the limit" : dollars(excess) + " over the limit"}
        </b>
        <span>{guarded ? "Repair" : "Candidate"}</span>
      </div>
    </div>
  );
}

function Exposure({
  index,
  pick,
}: {
  index: number;
  pick: (i: number) => void;
}) {
  const wave = candidate.waves[index];
  const affected = wave.cohorts[1];
  return (
    <div className="dc-card">
      <span className="dc-kicker">Recorded rollout · Synthetic orders</span>
      <h2>How much would rollback leave behind?</h2>
      <div className="dc-scale" role="group" aria-label="Exposure level">
        {candidate.waves.map((r, i) => (
          <button
            key={r.percent}
            aria-pressed={index === i}
            onClick={() => pick(i)}
          >
            {r.percent}%
          </button>
        ))}
      </div>
      <div className="dc-numbers" aria-live="polite">
        {[
          ["Orders exposed", count(wave.exposed)],
          ["Orders affected", wave.differences],
          ["Excess credit", usd(wave.delta)],
        ].map(([name, n]) => (
          <div key={name}>
            <span>{name}</span>
            <b>{n}</b>
          </div>
        ))}
      </div>
      <p>
        {affected.exposed
          ? affected.divergent +
            " of " +
            affected.exposed +
            " concurrent orders broke the rule. Rollback prevents future errors. Posted credits still need reconciliation."
          : "This sample contains no concurrent orders. The first affected order appears at the 5% checkpoint."}
      </p>
      <details>
        <summary>Inspect the affected orders</summary>
        {candidate.incidents
          .filter((order) => order.id <= wave.exposed)
          .map((r) => (
            <div className="dc-line" key={r.id}>
              <span>Order {r.id}</span>
              <b>{credits(r.postings)}</b>
              <span>+{usd(r.centDelta)}</span>
            </div>
          ))}
        {!wave.differences && <p>No differences in this sample.</p>}
      </details>
    </div>
  );
}

const views = [...steps, "Compare", "Counsel", "Database", "Review"].map((x) =>
  x.toLowerCase(),
);
function position(route: string, previousStep: number) {
  const slide = chapters.findIndex((chapter) => chapter.id === route);
  const step = slide >= 0 ? previousStep : Math.max(0, views.indexOf(route));
  return { step, slide };
}

export function Decision() {
  const [{ step, slide }, navigate] = useState(position("overview", 0));
  const [session, renew] = useState({
    key: "",
    generation: 0,
    initial: empty,
    origin: "",
  });
  const presenting = slide >= 0;
  useEffect(() => {
    let current = "";
    const sync = () => {
      const hash = location.hash.slice(1).toLowerCase();
      const key = sessionKey();
      if (key !== current) {
        current = key;
        const draft = resume(key, views);
        const initial = draft ?? empty;
        renew({ key, generation: 0, initial, origin: draft ? "tab" : "" });
        navigate(position(hash || "overview", views.indexOf(initial.view)));
      } else {
        navigate((previous) => position(hash, previous.step));
      }
    };
    sync();
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);
  function show(view: string, replace = false) {
    if (replace) history.replaceState(null, "", "#" + view);
    else location.hash = view;
    navigate((previous) => position(view, previous.step));
    window.scrollTo(0, 0);
    requestAnimationFrame(() =>
      document
        .querySelector<HTMLElement>("main h1")
        ?.focus({ preventScroll: true }),
    );
  }
  function start(selected?: Selection) {
    const initial = selected
      ? { selected, saved: selected, view: "repair" }
      : empty;
    renew((previous) => ({
      key: previous.key,
      generation: previous.generation + 1,
      initial,
      origin: selected ? "file" : "",
    }));
    show(initial.view, !selected);
  }
  return (
    <>
      {!presenting && <Top />}
      <main
        className={presenting ? "sp" : "dc"}
        data-slide={presenting ? slide : undefined}
        data-decision={presenting ? chapters[slide].id : views[step]}
      >
        {presenting && (
          <Presentation
            initial={slide}
            move={(i) => show(chapters[i].id, true)}
            exit={() => show(views[step], true)}
            openRepair={() => show("repair", true)}
          />
        )}
        <div hidden={presenting} className={styles.stage}>
          <Investigation
            key={session.key + "-" + session.generation}
            session={session}
            presenting={presenting}
            start={start}
            step={step}
            go={(i) => show(views[i])}
            present={() => show("present")}
          />
        </div>
      </main>
    </>
  );
}

function Investigation({
  session,
  start,
  step,
  go,
  present,
  presenting,
}: {
  session: { key: string; initial: typeof empty; origin: string };
  start: (selection?: Selection) => void;
  step: number;
  go: (i: number) => void;
  present: () => void;
  presenting: boolean;
}) {
  const review = useReviewSession(
    session.key,
    views[step],
    session.initial,
    presenting,
  );
  const { combined, total: assertTotal, wave } = review.selected;
  const [confirm, ask] = useState<Selection | "reset" | null>(null);
  const [runs, record] = useState<Row[]>([]);
  const [pending, wait] = useState(false),
    [error, warn] = useState(false);
  const query = useRunQuery();
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  function interrupt() {
    active.current?.abort();
    active.current = null;
    wait(false);
  }
  useEffect(() => {
    if (presenting) interrupt();
    ask(null);
  }, [presenting, step]);
  function discard(selection?: Selection) {
    if (review.dirty) ask(selection ?? "reset");
    else start(selection);
  }
  function reset(event: MouseEvent<HTMLButtonElement>) {
    if (review.dirty) event.currentTarget.focus({ preventScroll: true });
    discard();
  }
  function choose(change: Partial<Selection>) {
    interrupt();
    record([]);
    warn(false);
    review.update(change);
  }
  function pick(index: number) {
    if (wave !== index) choose({ wave: index });
  }
  const current = candidate.waves[wave];
  const verified = runs.length === 3;
  async function run() {
    if (active.current) return;
    const control = new AbortController();
    active.current = control;
    const timeout = setTimeout(() => control.abort(), 15000);
    wait(true);
    warn(false);
    record([]);
    try {
      const rows: Row[] = [];
      for (let i = 0; i < baseline.length; i++) {
        rows.push(await replay(i, control.signal));
      }
      control.signal.throwIfAborted();
      record(rows);
      review.verified();
    } catch {
      if (active.current === control) warn(true);
    } finally {
      clearTimeout(timeout);
      if (active.current === control) {
        active.current = null;
        wait(false);
      }
    }
  }
  const titles = [
    "Release decision",
    "The change",
    "The missing assertion",
    "Customer impact",
    "Verify the repair",
    "Compare the repairs",
    "Audit an AI decision",
    "Concurrent refunds",
    "Review a saved decision",
  ];
  return (
    <>
      {confirm && (
        <DiscardDialog
          replacing={confirm !== "reset"}
          cancel={() => ask(null)}
          confirm={() => start(confirm === "reset" ? undefined : confirm)}
        />
      )}
      <div className="dc-top">
        <div>
          <div className="dc-kicker">
            {step === 6
              ? "Local model studies · v14.0"
              : "Northstar · PAYMENT-482"}
          </div>
          <h1 tabIndex={-1}>{titles[step]}</h1>
        </div>
        <div className="sc-actions">
          <Link className="sc-slim dc-workshop14" href={"/challenge" + query}>
            Five-minute challenge <ArrowRight aria-hidden="true" />
          </Link>
          <button className="sc-slim" onClick={reset}>
            <RotateCcw />
            Reset demo
          </button>
          <button onClick={present}>
            <Projector />
            Present · 3 min
          </button>
        </div>
      </div>
      <div
        className="dc-steps"
        role="navigation"
        aria-label="Investigation steps"
      >
        {steps.map((label, i) => (
          <button
            key={label}
            aria-current={step === i ? "step" : undefined}
            onClick={() => go(i)}
          >
            <span>{i === 0 ? <GitMerge /> : "0" + i}</span>
            {label}
          </button>
        ))}
      </div>
      <div className="sc-switch">
        <span className="dc-source">
          <span />
          Synthetic evidence · v14.0
        </span>
        <button aria-pressed={step === 5} onClick={() => go(5)}>
          <Columns3 />
          Compare repairs
        </button>
        <button aria-pressed={step === 7} onClick={() => go(7)}>
          <DatabaseIcon /> Database trials
        </button>
        <button aria-pressed={step === 6} onClick={() => go(6)}>
          <Calculator />
          AI audit
        </button>
        <button aria-pressed={step === 8} onClick={() => go(8)}>
          <FileInput /> Open review
        </button>
      </div>
      {review.unavailable && review.dirty && (
        <div className={styles.notice} role="status">
          Tab storage is unavailable. Download the decision before leaving or
          refreshing.
        </div>
      )}
      {session.origin && step === 4 && !verified && !pending && !error && (
        <div className="rr-restored" role="status">
          <CheckCircle2 />{" "}
          {session.origin === "tab"
            ? "Resumed in this tab."
            : "Review restored."}{" "}
          Run the controls for fresh results.
        </div>
      )}
      {step === 8 ? (
        <ReviewFile restore={discard} />
      ) : step === 7 ? (
        <Database />
      ) : step === 6 ? (
        <Counsel />
      ) : step === 5 ? (
        <Comparison live={() => go(4)} />
      ) : step === 0 ? (
        <>
          <section className="dc-hero">
            <div className="dc-copy">
              <span className="dc-pill">
                <ShieldAlert /> Block candidate
              </span>
              <h2>
                Two passing branches.
                <br />
                One{" "}
                <span className="dc-highlight">
                  {dollars(excess)} overpayment.
                </span>
              </h2>
              <p>
                The wallet and portal each refunded the same{" "}
                {dollars(trace.original)} payment. Both requests succeeded.
                Together they exceeded the limit.
              </p>
              <button onClick={() => go(1)}>
                Trace the decision <ArrowRight />
              </button>
            </div>
            <Receipt />
          </section>
          <section className="dc-overview">
            <div className="dc-row">
              <h2>At full exposure</h2>
              <span>Recorded simulation · {count(full.exposed)} orders</span>
            </div>
            <div className="dc-metrics">
              {[
                [
                  count(full.differences),
                  "Affected orders",
                  "All " + full.cohorts[1].exposed + " concurrent orders",
                ],
                [
                  dollars(candidate.rollbackRemaining),
                  "Excess after rollback",
                  candidate.corrections.length + " corrections needed",
                ],
                [
                  count(repaired.differences),
                  "Differences after repair",
                  "Across " + count(repaired.exposed) + " replayed orders",
                ],
              ].map(([n, label, detail]) => (
                <div key={label}>
                  <strong>{n}</strong>
                  <div>
                    <b>{label}</b>
                    <span>{detail}</span>
                  </div>
                </div>
              ))}
            </div>
          </section>
          <section className={styles.feature} aria-labelledby="java-title">
            <div>
              <span className="dc-kicker">Java · JUnit</span>
              <h2 id="java-title">Two passing tests missed leap day.</h2>
              <p>
                Follow a one-line date change from a green build to a failing
                regression test and a verified repair.
              </p>
            </div>
            <Link href={"/regression" + query}>
              Trace the Java change <ArrowRight />
            </Link>
          </section>
          <div className="dc-row dc-foot">
            <span>
              Next action · Enforce the shared limit when the credit posts.
            </span>
            <a href={"/investigate" + query}>
              Explore all five experiments <ArrowUpRight />
            </a>
          </div>
        </>
      ) : (
        <>
          {step === 1 && (
            <div className="dc-grid">
              <section className="dc-card">
                <span className="dc-kicker">Recorded Git history</span>
                <h2>Both branches pass alone.</h2>
                <p>
                  Two feature flags change in separate commits. A real merge of
                  this controlled repository enables both channels.
                </p>
                {[wallet, portal].map((b) => (
                  <div className="dc-line" key={b.name}>
                    <GitBranch />
                    <b>{b.name}.json</b>
                    <code>{b.commit.slice(0, 7)}</code>
                    <span className="dc-good">
                      {dollars(b.actual)} · {b.status}
                    </span>
                  </div>
                ))}
                <div className="dc-line">
                  <GitMerge />
                  <b>Merged</b>
                  <code>{merged.commit.slice(0, 7)}</code>
                  <span className="dc-bad">
                    {dollars(amount)} · {merged.status}
                  </span>
                </div>
                <details>
                  <summary>See the source changes</summary>
                  <pre>
                    {[wallet, portal]
                      .map(
                        (b) =>
                          b.commit + "\n" + b.name + ".json\n− false\n+ true",
                      )
                      .join("\n\n")}
                  </pre>
                </details>
              </section>
              <section className="dc-card">
                <span className="dc-kicker">Compare behavior</span>
                <h2>What changes after the merge?</h2>
                <div className="dc-scale">
                  {["Separate orders", "Same order"].map((s, i) => (
                    <button
                      key={s}
                      aria-pressed={combined === !!i}
                      onClick={() =>
                        combined !== !!i && choose({ combined: !!i })
                      }
                    >
                      {s}
                    </button>
                  ))}
                </div>
                <div className="dc-note" aria-live="polite">
                  <strong>
                    {combined
                      ? dollars(amount) +
                        " against one " +
                        dollars(trace.original) +
                        " payment"
                      : "Each branch stays within its own limit"}
                  </strong>
                  <p>
                    {combined
                      ? "The two features now share one balance. The payment rule spans both code paths."
                      : "In the branch controls, the wallet and portal each operate on a fresh payment. Neither can expose the interaction."}
                  </p>
                </div>
                <a href={"/investigate" + query + "#history"}>
                  Inspect flags and rollout order <ArrowUpRight />
                </a>
              </section>
            </div>
          )}
          {step === 2 && (
            <div className="dc-grid">
              <section className="dc-card">
                <span className="dc-kicker">Recorded test results</span>
                <h2>Which check would catch it?</h2>
                {probes.slice(0, 3).map((c) => (
                  <div className="dc-line" key={c.probe}>
                    <CheckCircle2 />
                    <span>{c.label}</span>
                    <b className="dc-good">Pass</b>
                  </div>
                ))}
                <button
                  className="dc-toggle"
                  aria-pressed={assertTotal}
                  onClick={() => choose({ total: !assertTotal })}
                >
                  {assertTotal ? "Remove" : "Add"} total credits check
                </button>
                <div className="dc-note" aria-live="polite">
                  <strong className={assertTotal ? "dc-bad" : ""}>
                    {assertTotal
                      ? "Fail · " +
                        dollars(amount) +
                        " exceeds " +
                        dollars(trace.original)
                      : "Three passes · Shared limit untested"}
                  </strong>
                  <p>
                    {assertTotal
                      ? "Assert the sum of all posted credits against the original payment, including simultaneous requests."
                      : "Each receipt is individually valid. Can their credits coexist on one order?"}
                  </p>
                </div>
              </section>
              <section className="dc-card dc-deep">
                <span className="dc-kicker">Concurrent replay · Same rule</span>
                <Receipt />
                <code>sum(credits) &lt;= payment.amount</code>
                <p>
                  The branch study and this replay use separate fixtures with
                  the same amounts and limit.
                </p>
              </section>
            </div>
          )}
          {step === 3 && (
            <div className="dc-grid">
              <Exposure index={wave} pick={pick} />
              <section className="dc-card dc-deep">
                <span className="dc-kicker">Rollout checkpoints</span>
                <h2>Where did the first failure appear?</h2>
                <div className="dc-plot">
                  {candidate.waves.map((w, i) => (
                    <button
                      key={w.percent}
                      aria-pressed={wave === i}
                      onClick={() => pick(i)}
                    >
                      <b>
                        {w.differences}
                        <span className="sr-only"> affected at </span>
                      </b>
                      <i
                        style={{
                          height: 4 + (105 * w.differences) / full.differences,
                        }}
                      />
                      <span>{w.percent}%</span>
                    </button>
                  ))}
                </div>
                <p>
                  Order {trace.id} was the first failure. At full exposure,{" "}
                  {(100 * (1 - full.differences / full.exposed)).toFixed(1)}% of
                  orders matched while every concurrent order diverged.
                </p>
              </section>
            </div>
          )}
          {step === 4 && (
            <div className="dc-grid">
              <section className="dc-card">
                <span className="dc-kicker">Live Python replay</span>
                <h2>Test the fix both ways.</h2>
                <p>
                  The local service replays requests in order. A valid split
                  must still work. A request one cent over must be refused.
                </p>
                {baseline.map((r, i) => (
                  <div className="dc-line" key={r.case}>
                    <b>{credits(r.input.requests)}</b>
                    <span>
                      {verified
                        ? "Posted " + credits(runs[i].repair)
                        : "Expect " + credits(r.expected)}
                    </span>
                    {verified && <CheckCircle2 aria-label="Matched" />}
                  </div>
                ))}
                <button
                  className="dc-run"
                  disabled={pending}
                  onClick={() => void run()}
                >
                  <Play />
                  {pending
                    ? "Checking…"
                    : verified
                      ? "Run again"
                      : "Run three controls"}
                </button>
                <div aria-live="polite">
                  {error ? (
                    <p role="alert">
                      Verification unavailable or a result changed. The
                      candidate remains blocked. Retry with the local API
                      running.
                    </p>
                  ) : verified ? (
                    <div className="dc-note">
                      <strong className="dc-good">
                        3 of 3 repair checks matched
                      </strong>
                      <p>
                        The candidate failed two. The repair kept the valid
                        split and rejected both excess credits.
                      </p>
                      <DownloadReview
                        key={[combined, assertTotal, wave].join("-")}
                        selection={{ combined, total: assertTotal, wave }}
                        rows={runs}
                        onExport={review.exported}
                      />
                    </div>
                  ) : (
                    <p>
                      Recorded expectations. Run the controls for fresh
                      observations.
                    </p>
                  )}
                </div>
              </section>
              <section className="dc-card dc-deep">
                <span className="dc-kicker">
                  Recorded repair · Shared limit
                </span>
                <Receipt guarded />
                <p>
                  The second request now sees{" "}
                  {dollars(trace.original - wallet.actual)} remaining. A{" "}
                  {dollars(portal.actual)} refund is declined. Earlier
                  overpayments still need separate corrections.
                </p>
                <button className="sc-link" onClick={() => go(7)}>
                  Test concurrent writes in PostgreSQL <ArrowRight />
                </button>
                <button className="sc-link" onClick={() => go(5)}>
                  Why a blanket rejection fails <ArrowRight />
                </button>
                <a href={"/investigate" + query + "#case"}>
                  Ask about this refund <ArrowUpRight />
                </a>
              </section>
            </div>
          )}
          <div className="dc-path" role="group" aria-label="Review summary">
            <span>
              <CornerDownRight /> Evidence so far
            </span>
            <b>Candidate blocked</b>
            {step >= 2 && (
              <span>
                {assertTotal ? "Total check failed" : "Total check omitted"}
              </span>
            )}
            {step >= 3 && (
              <span>
                {current.percent}% exposure · {usd(current.delta)} excess
              </span>
            )}
            {step === 4 && (
              <span>{verified ? "Repair checked" : "Live replay pending"}</span>
            )}
          </div>
          <div className="dc-row dc-controls">
            <button className="plain" onClick={() => go(step - 1)}>
              <ArrowLeft />
              Back
            </button>
            {step < 4 ? (
              <button onClick={() => go(step + 1)}>
                Next · {steps[step + 1]} <ArrowRight />
              </button>
            ) : (
              <button onClick={reset}>
                <RotateCcw />
                Restart
              </button>
            )}
          </div>
        </>
      )}
    </>
  );
}
