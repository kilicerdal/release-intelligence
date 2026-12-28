"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowDownToLine,
  BookOpen,
  GitCompareArrows,
  Activity,
  ShieldCheck,
  Scale,
  RefreshCcw,
  SquareTerminal,
  BrainCircuit,
  ListChecks,
} from "lucide-react";
import {
  Top,
  useReport,
  Waiting,
  usd,
  useRunQuery,
  usePageTitle,
} from "../release";
import { type Archive, Intro, Next, Status, Table } from "./shared";
import { Blind } from "./review";
import { Replay } from "./replay";
import { Study, Resilience, Policy } from "./evidence";
import "./lab.css";

const sections = [
  { name: "Case study", hash: "story", icon: BookOpen },
  { name: "Compare picks", hash: "review", icon: GitCompareArrows },
  { name: "Test replay", hash: "replay", icon: SquareTerminal },
  { name: "AI study", hash: "study", icon: BrainCircuit },
  { name: "Reliability", hash: "reliability", icon: Activity },
  { name: "Policy & rollout", hash: "policy", icon: Scale },
];
export default function Lab() {
  const query = useRunQuery();
  const [route, setRoute] = useState("");
  const dirty = useRef(false);
  useEffect(() => {
    let previous = "";
    const sync = () => {
      const next = location.hash.slice(1) || "story";
      if (next === previous) return;
      if (
        dirty.current &&
        !window.confirm(
          "Discard this unfinished review and leave the comparison?",
        )
      ) {
        history.replaceState(null, "", "#" + previous);
        return;
      }
      previous = next;
      dirty.current = false;
      setRoute(next);
      window.scrollTo(0, 0);
    };
    const leave = (e: BeforeUnloadEvent) => {
      if (dirty.current) {
        e.preventDefault();
        e.returnValue = true;
      }
    };
    sync();
    window.addEventListener("beforeunload", leave);
    window.addEventListener("hashchange", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("beforeunload", leave);
    };
  }, []);
  const [section, num, mode] = route.split("/"),
    id = [4, 5, 8, 16].includes(Number(num))
      ? Number(num)
      : section === "review"
        ? 5
        : 8;
  const current = sections.find((t) => t.hash === section)?.hash || "story";
  usePageTitle(
    (sections.find((t) => t.hash === current)?.name ?? "Case study") +
      " · Evidence lab",
  );
  // Keep recorded results out of the anonymous comparison until the vote.
  const { data, error, reload } = useReport<Archive>(
    route && current !== "review" ? "lab/archive" : "",
  );
  return (
    <>
      <Top queue />
      <main className="rl">
        <div className="rl-head">
          <div>
            <small>Northstar / Settlement</small>
            <h1>Evidence lab</h1>
          </div>
          <div className="rl-tools">
            <span className="rl-meta">
              <ShieldCheck />
              Synthetic data · Local only
            </span>
            {current !== "review" && (
              <a
                className="rl-light"
                href="/api/lab/artifacts/observations.json"
                download
              >
                <ArrowDownToLine />
                Evidence
              </a>
            )}
          </div>
        </div>
        <div className="rl-tabs" role="navigation" aria-label="Evidence lab">
          {sections.map((t) => (
            <a
              href={"#" + t.hash}
              key={t.hash}
              aria-current={t.hash === current ? "page" : undefined}
            >
              <t.icon />
              {t.name}
            </a>
          ))}
        </div>
        {current === "review" ? (
          <div key={route} className="rl-view">
            <Blind
              dirty={dirty}
              id={id}
              mode={
                mode === "pilot"
                  ? "pilot"
                  : mode === "practice"
                    ? "practice"
                    : "study"
              }
            />
          </div>
        ) : !data || error ? (
          <Waiting message={error} retry={reload} />
        ) : (
          <div key={route} className="rl-view">
            {current === "story" ? (
              <Story data={data} query={query} />
            ) : current === "replay" ? (
              <Replay id={id} data={data} />
            ) : current === "study" ? (
              <Study data={data} />
            ) : current === "reliability" ? (
              <Resilience data={data} />
            ) : (
              <Policy data={data} />
            )}
          </div>
        )}
        <div className="rl-foot">
          <span>Release Intelligence · Independent engineering lab</span>
          <a href={"/reviews" + query}>
            Human review queue <ArrowRight />
          </a>
        </div>
      </main>
    </>
  );
}

const guide = [
  {
    title: "Read the green build",
    time: "0:00",
    text: "Nine checks passed. Four called settlement, and three reached the change. None retried a payment after losing its confirmation.",
  },
  {
    title: "Challenge the repair",
    time: "0:35",
    text: "A stable payment key fixes the duplicate debit at $25. Try $500.01. The next attempt checks the remaining funds before looking up the existing debit.",
  },
  {
    title: "Compare recommendations",
    time: "1:15",
    text: "A replay of a completed payment can pass while a retry after two timeouts still fails. Choose a test before seeing which reviewer proposed it.",
  },
  {
    title: "Verify and decide",
    time: "2:15",
    text: "Run the same assertion against the candidate, the repair and the reintroduced failure. A reviewer decides what to do with the evidence.",
  },
];
function Story({ data, query }: { data: Archive; query: string }) {
  const [stage, select] = useState(0),
    [large, swap] = useState(false);
  const capture = data.observations.comparison[Number(large)];
  const incident = data.observations.examples.find((r) => r.case === 8)!
    .evidence.runs[0];
  return (
    <>
      <div className="rl-cover">
        <div>
          <small>
            <span className="rl-live" /> Guided investigation · 3 min
          </small>
          <h2>
            One recorded debit.
            <br />
            <span>$25 missing.</span>
          </h2>
          <p>
            Two confirmations time out. The receipt says settled. Why did a $25
            payment reduce the balance by $50?
          </p>
          <div className="rl-tools">
            <button
              onClick={() => {
                const target = document.getElementById("guide");
                target?.focus({ preventScroll: true });
                target?.scrollIntoView({ block: "start" });
              }}
            >
              Inspect the evidence <ArrowRight />
            </button>
            <a href="#review/5/study">Try another case</a>
          </div>
        </div>
        <div className="rl-ledger">
          <div className="rl-between">
            <span>PAYMENT TRACE</span>
            <span>CASE 08</span>
          </div>
          <div className="rl-trace">
            {incident.actual.statuses.map((v, i) => (
              <div key={i} className={v === 200 ? "settled" : ""}>
                <div>
                  <span />
                </div>
                <strong>HTTP {v}</strong>
                <span>{v === 200 ? "Settled" : "Timed out"}</span>
              </div>
            ))}
          </div>
          <div className="rl-total">
            <div>
              <span>Expected</span>
              <b>{usd(incident.expected.balance)}</b>
            </div>
            <div>
              <span>Observed</span>
              <b>{usd(incident.actual.balance)}</b>
            </div>
            <div>
              <span>Debit IDs</span>
              <b>{incident.actual.debits}</b>
            </div>
          </div>
        </div>
      </div>
      <section
        className="rl-guide"
        id="guide"
        tabIndex={-1}
        aria-label="Guided investigation"
      >
        <div className="rl-rail">
          <small>Investigation</small>
          {guide.map((g, i) => (
            <button
              key={i}
              aria-pressed={stage === i}
              onClick={() => select(i)}
            >
              <span>{g.time}</span>
              {g.title}
            </button>
          ))}
        </div>
        <div className="rl-pad">
          <Intro
            over={
              "Step 0" +
              (stage + 1) +
              " / 04 · " +
              (stage < 2 ? "Simulated PR #184" : "Case 08 · Separate variant")
            }
            title={guide[stage].title}
          >
            {guide[stage].text}
          </Intro>
          {stage === 0 ? (
            <>
              <div className="rl-metrics">
                {[
                  ["9", "Checks passed"],
                  ["4", "Called the API"],
                  ["3", "Reached change"],
                  ["0", "Verified retry"],
                ].map(([n, t]) => (
                  <div key={n}>
                    <b>{n}</b>
                    <span>{t}</span>
                  </div>
                ))}
              </div>
              <a className="rl-inline" href="/#map/SET-104">
                Inspect the original impact map <ArrowRight />
              </a>
            </>
          ) : stage === 1 ? (
            <>
              <div className="rl-tools">
                {[false, true].map((v) => (
                  <button
                    className="rl-light"
                    key={String(v)}
                    aria-pressed={large === v}
                    onClick={() => swap(v)}
                  >
                    {v ? "$500.01" : "$25.00"}
                  </button>
                ))}
              </div>
              <Table
                titles={["Version", "Responses", "Balance", "Result"]}
                rows={capture.versions.map((v, i) => [
                  ["Original", "Stable key", "Reconciled"][i],
                  v.actual.statuses.join(" → "),
                  usd(v.actual.balance),
                  <Status key={i} value={v.outcome} />,
                ])}
              />
            </>
          ) : stage === 2 ? (
            <div className="rl-tools">
              <Next href="#review/8/study">Choose a test</Next>
              <a href="#review/16/pilot">
                Explore a second disagreement <ArrowRight />
              </a>
            </div>
          ) : (
            <div className="rl-tools">
              <Next href="#replay/8">Verify the counterexample</Next>
              <a href={"/reviews" + query}>
                <ListChecks />
                Open review queue
              </a>
            </div>
          )}
          <div className="rl-between rl-divider">
            <button
              className="rl-text"
              onClick={() => {
                select(0);
                swap(false);
              }}
            >
              <RefreshCcw />
              Restart
            </button>
            {stage < 3 && (
              <button onClick={() => select(stage + 1)}>
                Continue <ArrowRight />
              </button>
            )}
          </div>
        </div>
      </section>
      <div className="rl-two">
        <section className="rl-pad">
          <Intro
            over="Anonymous comparison"
            title="Which test would you choose?"
          >
            Try a different change. Choose a test before seeing the authors and
            outcomes. This is a public practice case.
          </Intro>
          <a href="#review/5/study">
            Compare anonymous suggestions <ArrowRight />
          </a>
        </section>
        <section className="rl-pad">
          <Intro over="Beyond the test suite" title="What survives a crash?">
            A worker stops after committing a $1,000 debit. Inspect the durable
            state, the restart and the second retry.
          </Intro>
          <a href="#reliability">
            Inspect recovery evidence <ArrowRight />
          </a>
        </section>
      </div>
    </>
  );
}
