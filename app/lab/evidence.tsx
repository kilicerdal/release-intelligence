import { useState, useEffect } from "react";
import { ArrowDownToLine, Play, ArrowRight, ShieldCheck } from "lucide-react";
import { request, usd } from "../release";
import { acceptsReceipt } from "../portal/contract";
import {
  foundBy,
  GradeInspector,
  ReplayComparison,
  SelectionOutcomes,
  UsageTable,
} from "./study-audit";
import {
  type Archive,
  type Traffic,
  Table,
  Intro,
  Next,
  Status,
  Save,
  labels,
  useAction,
} from "./shared";

export function Study({ data }: { data: Archive }) {
  const m = data.study;
  const [filter, change] = useState("All");
  const rows = m.by_case.filter((r) => filter === "All" || filter === r.family);
  return (
    <>
      <section className="rl-pad">
        <Intro
          over="v4 study · One test per synthetic change"
          title="What did the first test catch?"
        >
          The rules exposed the most defects. Only the smaller model chose the
          test that caught the missing $25 in case 8. Each method had one choice
          per change.
        </Intro>
        <div className="rl-metrics">
          {[
            [m.cases, "Synthetic changes"],
            [m.defects, "Seeded defects"],
            [m.detectable, "Detectable in catalog"],
            [m.incomplete, "Incomplete inputs"],
          ].map(([n, l]) => (
            <div key={l}>
              <b>{n}</b>
              <span>{l}</span>
            </div>
          ))}
        </div>
        <SelectionOutcomes data={data} />
        <p>
          <strong>Case 14 explains the gap.</strong> The 27B model picked a test
          that exposed a balance error. Its citation failed validation, so it
          earned no credit. Models needed a relevant line of code. Rules could
          select by priority alone.
        </p>
        <p>
          Twenty cases had been inspected before the study. These results
          describe this synthetic set only. No model can change a release
          decision.
        </p>
        <details>
          <summary>
            All five strategies · Credited discoveries, losses and latency
          </summary>
          <Metrics data={data} />
        </details>
      </section>
      <GradeInspector audit={data.audit} />
      <section className="rl-pad">
        <div className="rl-between">
          <h2>Case ledger</h2>
          <select
            aria-label="Change family"
            value={filter}
            onChange={(e) => change(e.target.value)}
          >
            {["All", ...new Set(m.by_case.map((r) => r.family))].map((f) => (
              <option key={f} value={f}>
                {f === "All" ? "All families" : f.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </div>
        <Table
          titles={[
            "Case",
            "Change family",
            "Evidence",
            "Revealing tests",
            "Found by",
          ]}
          rows={rows.map((r) => [
            [4, 5, 8, 16].includes(r.case) ? (
              <a key={r.case} href={"#review/" + r.case + "/study"}>
                #{r.case}
                <ArrowRight />
              </a>
            ) : (
              "#" + r.case
            ),
            r.family.replaceAll("_", " "),
            r.state,
            Object.keys(r.failures).join(", ") || "No fault",
            foundBy(data.audit, r.case) ||
              (!Object.keys(r.failures).length
                ? "—"
                : r.detectable
                  ? "Missed"
                  : "Outside inventory"),
          ])}
        />
        <ReplayComparison data={data} />
      </section>
      <section className="rl-pad">
        <Intro over="Coverage and provenance" title="What actually ran?">
          Two Qwen models ran locally. The 27B runner rejected the first schema
          request with HTTP 501. It retried in text mode using the same
          application validator. The study incurred no API fees.
        </Intro>
        <UsageTable data={data} />
        <p>
          <strong>Manual import only</strong> · {m.untested.join(", ")}. These
          assistants were untested in the study. A manually supplied product
          name cannot verify who wrote a response.
        </p>
        <details>
          <summary>Download evidence and checksums</summary>
          <h3>v4.1 replay and corrected coverage</h3>
          {Object.entries(data.supplement).map(([k, v]) => (
            <div className="rl-item" key={k}>
              <a download href={"/api/lab/supplement/" + k}>
                <ArrowDownToLine />
                v4.1-{k}
              </a>
              <p className="rl-hash">{v}</p>
            </div>
          ))}
          <h3>Original v4 study</h3>
          {Object.entries(data.manifest)
            .filter(([k]) => k !== "pilot" && k !== "bridge.json")
            .map(([k, v]) => (
              <div className="rl-item" key={k}>
                <a download href={"/api/lab/artifacts/" + k}>
                  <ArrowDownToLine />
                  {k}
                </a>
                <p className="rl-hash">{v}</p>
              </div>
            ))}
        </details>
        <Next href="#review/8/study">Replay case 8</Next>
      </section>
    </>
  );
}
function Metrics({ data }: { data: Archive }) {
  const m = data.study;
  const timed = m.methods.filter(
    (r) => data.audit.original_usage[r.name].timed_trials > 0,
  );
  const ms = (v: number | null) =>
    v === null ? "—" : v.toLocaleString() + " ms";
  return (
    <>
      <p>
        Only eligible picks that exposed a defect earned credit. The combined
        strategies reused recorded 27B responses. Three defects had no revealing
        test in the offered inventory.
      </p>
      <Table
        titles={[
          "Method",
          "Seeded defects",
          "All cases",
          "Detectable",
          "Wins / losses vs rules",
          "Safe requests",
          "Wrong picks",
        ]}
        rows={m.methods.map((r) => [
          labels[r.name] || r.name,
          r.discoveries + " / " + m.defects,
          r.discoveries + " / " + m.cases,
          r.discoveries + " / " + m.detectable,
          r.wins + " / " + r.losses,
          r.unnecessary_safe_requests + " / " + r.complete_safe,
          r.missed_picks,
        ])}
      />
      <p>
        A safe request means a test selected on a complete safe change. It
        measures potential extra work. A wrong pick is an accepted test that
        missed a defect.
      </p>
      <Table
        titles={[
          "Method",
          "Timed trials",
          "First",
          "Subsequent median",
          "Overall median",
          "p95",
        ]}
        rows={timed.map((r) => [
          labels[r.name] || r.name,
          data.audit.original_usage[r.name].timed_trials,
          ms(r.first_ms),
          ms(r.subsequent_median_ms),
          ms(r.median_ms),
          ms(r.p95_ms),
        ])}
      />
      <p>
        Times include model loading and any retry. Rules and replays have no
        independent model timing.
      </p>
      {timed.map((r) => (
        <p key={r.name}>
          <strong>{r.name}</strong> ·{" "}
          {Object.entries(r.responses)
            .map(([k, v]) => k + " " + v)
            .join(" · ")}
        </p>
      ))}
    </>
  );
}
export function Resilience({ data }: { data: Archive }) {
  const { crash, events, migration, load } = data.drill;
  return (
    <>
      <section className="rl-pad">
        <Intro
          over="Recorded PostgreSQL rehearsal"
          title="The worker stopped after the debit"
        >
          The payment consumed the full $1,000 balance. The worker exited with
          code {crash.exit} before acknowledging it. A fresh process finished
          reconciliation in {crash.recovery_ms} ms.
        </Intro>
        <Table
          titles={[
            "Checkpoint",
            "Balance",
            "State",
            "Postings",
            "Outbox events",
          ]}
          rows={[crash.at_commit, crash.after_restart, crash.after_retry].map(
            (s, i) => [
              ["Before acknowledgement", "After restart", "One more retry"][i],
              usd(s.balance),
              <Status key={i} value={s.state} />,
              s.debits,
              s.events,
            ],
          )}
        />
        <details>
          <summary>Delayed and duplicate delivery · seed {events.seed}</summary>
          <p>
            The terminal event arrived first. A naive projection would end in{" "}
            {events.naive_final}. The deduplicating projection remained{" "}
            {events.correct_final}. Times below are simulated delivery offsets.
          </p>
          <Table
            titles={["Offset", "Event", "Delivery", "Projection"]}
            rows={events.timeline.map((e) => [
              e.tick_ms + " ms",
              "#" + e.event + " · " + e.kind,
              e.applied ? "Applied" : "Duplicate",
              e.state,
            ])}
          />
        </details>
        <details>
          <summary>Interrupted migration and verified restore</summary>
          <p>
            The database rejected a premature constraint. The resumed backfill
            changed {migration.backfill_updates[0]} row and a further pass
            changed {migration.backfill_updates[1]}. A one-cent corruption was
            then detected. Restoring the snapshot took {migration.restore_ms}{" "}
            ms.
          </p>
          <p>Recovery point · {migration.point}</p>
          <p className="rl-hash">Before · {migration.snapshot.digest}</p>
          <p className="rl-hash">Restored · {migration.recovered.digest}</p>
        </details>
      </section>
      <section className="rl-pad">
        <Intro
          over="Bounded load · Recorded on one laptop"
          title="Does a faster response hide a fault?"
        >
          Ordinary traffic and the retry storm use the same 24 payments. A
          separate ingestion burst pauses one worker and exercises the offline
          rules fallback.
        </Intro>
        <Table
          titles={[
            "Workload",
            "Workers",
            "Calls",
            "Calls/s",
            "p95",
            "p99",
            "Queue p95",
            "Errors",
            "Violations",
          ]}
          rows={Object.entries(load).map(([k, v]) => [
            k,
            v.workers,
            v.requests,
            v.throughput,
            v.p95_ms + " ms",
            v.p99_ms + " ms",
            v.queue_p95_ms + " ms",
            v.error_rate * 100 + "%",
            v.violations,
          ])}
        />
        <p>
          Any invariant violation fails the drill. These small local runs
          describe this workload only.
        </p>
        <details>
          <summary>Three calibration runs and a separate validation</summary>
          <p>
            Each run used a fresh database. A p95 over twice the median baseline
            triggers investigation. This is a local comparison, with no
            production service target.
          </p>
          <Table
            titles={[
              "Workload",
              "Median p95",
              "Review above",
              "Validation p95",
              "Action",
            ]}
            rows={Object.entries(data.bands.bands).map(([k, v]) => [
              k,
              v.median + " ms",
              v.review_above_ms + " ms",
              v.validation_ms + " ms",
              v.review ? "Investigate" : "Within band",
            ])}
          />
        </details>
        <a href="/api/lab/artifacts/drill.json" download>
          <ArrowDownToLine />
          Download rehearsal
        </a>
      </section>
      <section className="rl-pad">
        <Intro
          over={"Hypothesis · seed " + data.properties.seed}
          title="Can the tests catch a broken implementation?"
        >
          Each Python fault has a reduced failing input and a passing control.
          The Java results cover the receipt validator only.
        </Intro>
        <Table
          titles={[
            "Fault",
            "Amount",
            "Responses requested",
            "Detected by",
            "Result",
          ]}
          rows={data.properties.results.map((v) => [
            v.mutant,
            usd(v.input.amount),
            v.input.timeouts.map((b) => (b ? "Lost" : "Received")).join(" → "),
            v.killed_by.join(", "),
            <Status key={v.mutant} value={v.status} />,
          ])}
        />
        <details>
          <summary>
            Java · {data.pit.filter((p) => p.status === "KILLED").length} of{" "}
            {data.pit.length} PIT mutations detected
          </summary>
          <Table
            titles={["Line", "Mutation", "Status"]}
            rows={data.pit.map((v) => [v.line, v.change, v.status])}
          />
          <a download href="/api/lab/artifacts/pit.xml">
            Download PIT results
          </a>
        </details>
        <Matrix />
      </section>
      <div className="rl-tools">
        <Next href="#policy">Compare release policies</Next>
      </div>
    </>
  );
}
function Matrix() {
  const [results, set] = useState<string[][]>([]),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  async function run() {
    wait(true);
    warn("");
    set([]);
    try {
      const rows = await Promise.all(
        ["v1", "v2"].flatMap((version) =>
          ["success", "optional", "wrong-unit", "error"].map(
            async (example) => {
              const response = await fetch(
                "/api/lab/contracts/" + version + "/" + example,
                { cache: "no-store" },
              );
              if (response.status !== (example === "error" ? 409 : 200))
                throw Error();
              const body = await response.json();
              return [
                version,
                example,
                String(response.status),
                version === "v1" && example !== "wrong-unit"
                  ? "Compatible"
                  : "Blocked",
                acceptsReceipt(response.status, body)
                  ? "Compatible"
                  : "Blocked",
              ];
            },
          ),
        ),
      );
      set(rows);
    } catch {
      warn("Contract endpoint unavailable.");
    } finally {
      wait(false);
    }
  }
  return (
    <details>
      <summary>Consumer compatibility matrix</summary>
      <p>
        Run the TypeScript receipt validator against two API versions. This
        checks synthetic receipts independently of the account portal. The Java
        column shows the expected legacy behavior, tested separately with REST
        Assured. Wrong monetary units must fail even on HTTP 200.
      </p>
      <button disabled={busy} onClick={run}>
        <Play />
        Check receipt validator
      </button>
      {error && <p role="alert">{error}</p>}
      {results.length > 0 && (
        <Table
          titles={[
            "API",
            "Fixture",
            "HTTP",
            "Java expectation",
            "TypeScript validator",
          ]}
          rows={results}
        />
      )}
    </details>
  );
}
type Shadow = {
  policy: Record<string, unknown>;
  workload: number;
  missed: number;
  unnecessary: number;
  rows: { case: number; reasons: string[]; age: number; defect: boolean }[];
};
type Simulation = {
  input: string;
  baseline: Shadow;
  proposed: Shadow;
  changed: number[];
};
export function Policy({ data }: { data: Archive }) {
  const [hours, set] = useState(72),
    [balance, requireBalance] = useState(true),
    [retry, escalate] = useState(false),
    [sim, show] = useState<Simulation>(),
    [error, warn] = useState("");
  const [traffic, update] = useState<Traffic>(data.observations.rollout),
    [live, ran] = useState(false);
  const action = useAction();
  useEffect(() => {
    let active = true;
    show(undefined);
    warn("");
    request<Simulation>("lab/policy", {
      freshness_hours: hours,
      require_balance: balance,
      escalate_retries: retry,
    })
      .then((d) => {
        if (active) show(d);
      })
      .catch((e) => {
        if (active) warn(e.message);
      });
    return () => {
      active = false;
    };
  }, [hours, balance, retry]);
  return (
    <>
      <section className="rl-pad">
        <Intro
          over="Shadow policy · No writes"
          title="Which holds earn their cost?"
        >
          Compare the same 28 cases with a 72-hour baseline. The first-test
          outcomes are recorded. Artifact ages, missing checks and policy
          decisions are simulated.
        </Intro>
        <div className="rl-options">
          <label>
            Maximum evidence age
            <select value={hours} onChange={(e) => set(Number(e.target.value))}>
              {[12, 24, 48, 72, 168].map((v) => (
                <option value={v} key={v}>
                  {v} hours
                </option>
              ))}
            </select>
          </label>
          <label className="rl-check">
            <input
              type="checkbox"
              checked={balance}
              onChange={() => requireBalance(!balance)}
            />
            Require balance evidence
          </label>
          <label className="rl-check">
            <input
              type="checkbox"
              checked={retry}
              onChange={() => escalate(!retry)}
            />
            Escalate retry changes
          </label>
        </div>
        {error && <p role="alert">{error}</p>}
        {sim && (
          <div aria-live="polite">
            <Table
              titles={[
                "Policy",
                "Missed defects",
                "Unnecessary holds",
                "Total reviews",
              ]}
              rows={[sim.baseline, sim.proposed].map((v, i) => [
                i ? "Proposed" : "Baseline",
                v.missed,
                v.unnecessary,
                v.workload,
              ])}
            />
            <h3>{sim.changed.length} decisions changed</h3>
            {sim.changed.length > 0 && (
              <Table
                titles={[
                  "Case",
                  "Age",
                  "Baseline",
                  "Proposed",
                  "Fault present",
                ]}
                rows={sim.changed.map((n) => {
                  const a = sim.baseline.rows[n - 1],
                    b = sim.proposed.rows[n - 1];
                  return [
                    "#" + n,
                    b.age + " h",
                    a.reasons.join(", ") || "Proceed",
                    b.reasons.join(", ") || "Proceed",
                    b.defect ? "Yes" : "No",
                  ];
                })}
              />
            )}
            <div className="rl-tools">
              <button
                className="rl-light"
                onClick={() => {
                  set(24);
                  requireBalance(false);
                  escalate(false);
                }}
              >
                Try freshness alone
              </button>
              <Save
                data={sim}
                name="shadow-policy.json"
                caption="Save comparison"
              />
            </div>
          </div>
        )}
      </section>
      <section className="rl-pad">
        <Intro
          over={
            live
              ? "Simulated traffic · Just executed"
              : "Simulated traffic · Recorded"
          }
          title={traffic.action}
        >
          The rules chose {labels[traffic.prediction].toLowerCase()}. The
          post-release simulation found a mismatch during{" "}
          {traffic.missed.map((k) => labels[k].toLowerCase()).join(", ")}. No
          real traffic or automated rollback is involved.
        </Intro>
        <Table
          titles={[
            "Simulation / version",
            "Test",
            "Receipt",
            "Balance",
            "State",
            "Latency",
            "Result",
          ]}
          rows={traffic.events.map((e) => [
            e.version + " · " + e.trace.slice(0, 6),
            labels[e.scenario],
            "HTTP " + e.receipt,
            usd(e.actual.balance),
            e.actual.state,
            e.latency_ms + " ms",
            <Status key={e.trace} value={e.outcome} />,
          ])}
        />
        <div className="rl-tools">
          <button
            disabled={action.busy}
            onClick={() =>
              action.call<Traffic>("rollout", {}, (r) => {
                update(r);
                ran(true);
              })
            }
          >
            <Play />
            Run simulation
          </button>
          <Save
            data={traffic}
            name="simulated-traffic.json"
            caption="Save traces"
          />
          <a href="#replay/8">
            Verify the missing test <ArrowRight />
          </a>
        </div>
        {action.error}
      </section>
      <section className="rl-pad">
        <Intro
          over="Independent review · Awaiting participants"
          title="A second service, a new reviewer"
        >
          The separate bike rental challenge compares first-test choices with
          and without a rule hint. An engineer supplies an unseen change. Both
          responses are sealed before the independent pricing check runs.
        </Intro>
        <p className="rl-meta">
          <ShieldCheck />
          Local kit · examples/challenge/README.md
        </p>
      </section>
    </>
  );
}
