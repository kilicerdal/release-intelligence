"use client";
import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import {
  ArrowRight,
  Check,
  Compass,
  CircleHelp,
  Download,
  FileText,
  GitPullRequest,
  GitBranch,
  Layers,
  Monitor,
  RotateCcw,
  ShieldCheck,
  ArrowUpRight,
  Search,
} from "lucide-react";
import { Challenge, scores } from "./Challenge";
import {
  Introduction,
  Trail,
  roles,
  Perspective,
  type Role,
  type Destination,
} from "./Review";
import { MapView } from "./Maps";
import { Simulator } from "./Simulator";
import {
  compare,
  finding,
  first,
  choices,
  money,
  recommendations,
  type Decision,
  type Review,
} from "./model";

const tabs = [
  ["decision", "Your call"],
  ["impact", "Impact graph"],
  ["simulator", "Simulator"],
  ["challenge", "You vs. AI"],
  ["architecture", "Architecture"],
  ["report", "Report"],
] as const;
type Tab = Destination;
const screens: readonly (readonly [Tab, string])[] = [
  ...tabs,
  ...roles.map((r) => [r.id, r.name] as const),
];
function Start({
  choice,
  record,
  go,
}: {
  choice: Decision | null;
  record: (v: Decision) => void;
  go: (v: Tab) => void;
}) {
  const outcome = useRef<HTMLHeadingElement>(null);
  return (
    <>
      <div className="st-case">
        <div className="st-invitation">
          <div className="st-tag">
            <GitPullRequest />
            Simulated PR #184<span>·</span>Northstar
          </div>
          <h1>{choice ? "The missing retry." : "Would you ship it?"}</h1>
          {!choice ? (
            <>
              <p>
                A new payment retry just passed all nine checks. The release is
                waiting for your call.
              </p>
              <div className="st-choices">
                {(["Approve release", "Investigate first"] as const).map(
                  (s, i) => (
                    <button
                      key={s}
                      onClick={() => {
                        flushSync(() => record(s));
                        outcome.current?.focus();
                      }}
                    >
                      {i ? <Search /> : <Check />}
                      {s}
                    </button>
                  ),
                )}
              </div>
              <small>
                No sign-in. Your choice stays in this tab and cannot deploy
                anything.
              </small>
            </>
          ) : (
            <>
              <h2 tabIndex={-1} ref={outcome}>
                You chose to {choice.toLowerCase()}.
              </h2>
              <p>
                Three tests reached the change. None retried after a debit
                committed and its confirmation disappeared.
              </p>
              <div className="st-choices">
                <button onClick={() => go("impact")}>
                  Trace the impact
                  <ArrowRight />
                </button>
                <button onClick={() => go("simulator")}>Run the replay</button>
              </div>
            </>
          )}
        </div>
        <div className="st-checks">
          {!choice ? (
            <>
              <div className="st-row">
                <div className="st-eyebrow">Candidate checks</div>
                <ShieldCheck />
              </div>
              <div className="st-tally">
                9 / 9 <span>passed</span>
              </div>
              <div className="st-green" aria-hidden="true">
                {Array.from({ length: 9 }, (_, i) => (
                  <span key={i}>
                    <Check />
                  </span>
                ))}
              </div>
              <div className="st-row">
                <span>
                  <Layers /> API tests
                </span>
                <b>6 passed</b>
              </div>
              <div className="st-row">
                <span>
                  <Monitor /> Browser journeys
                </span>
                <b>3 passed</b>
              </div>
              <div className="st-row">
                <span>
                  <GitBranch /> Branch
                </span>
                <code>fix/settlement-retry</code>
              </div>
            </>
          ) : (
            <>
              <div className="st-eyebrow">
                Separate diagnostic · $25 transfer
              </div>
              <div className="st-tally st-short">
                $25 <span>missing</span>
              </div>
              <div className="st-row">
                Expected balance<b>$975.00</b>
              </div>
              <div className="st-row">
                Observed balance<b>$950.00</b>
              </div>
              <div className="st-row">
                Debit postings<b>2 instead of 1</b>
              </div>
            </>
          )}
        </div>
      </div>
      <div className="st-decision-foot">
        <div>
          <CircleHelp />
          <div>
            <b>{choice ? "What changed?" : "Your task as release reviewer"}</b>
            <p>
              {choice
                ? "The original debit key used just the transfer ID. Adding an attempt number lets a retry post the same payment twice."
                : "Decide whether the checks are enough. Then inspect the evidence, compare three builds and record a recommendation."}
            </p>
          </div>
        </div>
        <div>
          <FileText />
          <div>
            <b>About this exercise</b>
            <p>
              Fictional provider, synthetic payments and recorded model choices.
              The tour runs in your browser. No account or API key is required.
            </p>
          </div>
        </div>
      </div>
    </>
  );
}

export function Studio({ offline = false }: { offline?: boolean }) {
  const [tab, change] = useState<Tab>("decision");
  const [choice, record] = useState<Decision | null>(null);
  const [plan, test] = useState<number[]>([0]);
  const [scenario, configure] = useState(first);
  const [votes, vote] = useState<string[]>([]);
  const [round, select] = useState(0);
  const [review, decide] = useState<Review>(choices[0]);
  const [message, notify] = useState("");
  const [saving, busy] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const guide = useRef<HTMLDialogElement>(null);
  const [role, chooseRole] = useState<Role | null>(null);
  const reset = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    function sync() {
      const target =
        screens.find(([key]) => location.hash === "#" + key)?.[0] ?? "decision";
      change(target);
      const persona = roles.find((r) => r.id === target);
      if (persona) chooseRole((active) => (active ? persona.id : null));
    }
    function follow() {
      // Focus the committed panel before someone can start typing in it.
      // A deferred focus can steal the first edit from the payment field.
      flushSync(sync);
      panel.current?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
    sync();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => {
    const update = () => {
      document.title =
        screens.find(([key]) => key === tab)![1] +
        " · Interactive tour · Release Intelligence";
    };
    const frame = requestAnimationFrame(update);
    return () => cancelAnimationFrame(frame);
  }, [tab]);
  function go(t: Tab) {
    location.hash = t;
  }
  function restart() {
    chooseRole(null);
    record(null);
    configure(first);
    test([0]);
    vote([]);
    select(0);
    notify("");
    decide(choices[0]);
    reset.current?.close();
    go("decision");
  }
  async function download() {
    busy(true);
    notify("");
    try {
      const { buildBrief } = await import("./brief");
      const bytes = await buildBrief({
        decision: choice,
        review,
        scenario,
        scores: scores(votes),
        played: votes.length,
      });
      const url = URL.createObjectURL(
        new Blob([new Uint8Array(bytes)], { type: "application/pdf" }),
      );
      const a = document.createElement("a");
      a.href = url;
      a.download = "Northstar-184-release-brief.pdf";
      document.body.append(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      notify("PDF prepared for this scenario. Check your downloads.");
    } catch {
      notify("Could not prepare the PDF. Try downloading again.");
    } finally {
      busy(false);
    }
  }
  const states = compare(scenario),
    last = states[states.length - 1];
  return (
    <main className="studio">
      <div className="st-nav-head">
        <span>
          <span className="st-tour-title">
            Interactive tour <i />
          </span>
          {offline ? "Portable edition" : "Synthetic data"}
        </span>
        <div className="st-actions">
          <button
            className="st-text"
            aria-haspopup="dialog"
            onClick={() => guide.current?.showModal()}
          >
            <Compass />
            {role ? "Change role" : "Guided review"}
          </button>
          <button
            className="st-text"
            onClick={() => reset.current?.showModal()}
          >
            <RotateCcw /> Start over
          </button>
        </div>
      </div>
      <nav className="st-nav" aria-label="Tour sections">
        {tabs.map(([key, title], i) => (
          <a
            key={key}
            href={"#" + key}
            aria-current={tab === key ? "page" : undefined}
          >
            <span>0{i + 1}</span>
            {title}
          </a>
        ))}
      </nav>
      {role && (
        <Trail
          role={role}
          selected={choice !== null}
          tab={tab}
          go={go}
          end={() => chooseRole(null)}
        />
      )}
      <div
        className="st-content"
        ref={panel}
        tabIndex={-1}
        role="region"
        aria-label={screens.find(([k]) => k === tab)![1]}
      >
        {tab !== "decision" && (
          <h1 className="st-sr">
            Interactive tour · {screens.find(([k]) => k === tab)![1]}
          </h1>
        )}
        {roles.map((r) =>
          tab === r.id ? (
            <Perspective
              plan={plan}
              test={test}
              role={r.id}
              key={r.id}
              go={go}
              offline={offline}
              scenario={scenario}
              configure={configure}
            />
          ) : null,
        )}
        {tab === "decision" && (
          <Start choice={choice} record={record} go={go} />
        )}
        {tab === "impact" && (
          <MapView
            key="impact"
            system={false}
            offline={offline}
            next={() => go("simulator")}
          />
        )}
        {tab === "simulator" && (
          <Simulator
            scenario={scenario}
            onChange={configure}
            report={() => go("report")}
          />
        )}
        {tab === "challenge" && (
          <Challenge
            votes={votes}
            vote={vote}
            idx={round}
            set={select}
            offline={offline}
            finish={() => go("report")}
          />
        )}
        {tab === "architecture" && (
          <MapView
            key="architecture"
            system
            offline={offline}
            next={() => go("report")}
          />
        )}
        {tab === "report" && (
          <>
            <div className="st-headline">
              <div>
                <div className="st-eyebrow">Northstar · Simulated PR #184</div>
                <h2>Executive release brief.</h2>
              </div>
              <p>
                Review the final step of your scenario and choose a
                recommendation. The original coverage gap remains open.
              </p>
            </div>
            <div className="st-panel st-report">
              <div>
                <div className="st-eyebrow">Policy status</div>
                <h3>Needs review</h3>
                <p>
                  SET-104 has no direct proof in the nine original checks. A
                  separate diagnostic found a $25 shortfall.
                </p>
                <div className="st-row">
                  Initial choice<b>{choice || "No vote"}</b>
                </div>
                <div className="st-row">
                  Payment<b>{money(scenario.amount)}</b>
                </div>
                <div className="st-row">
                  Candidate balance<b>{money(last[0].balance)}</b>
                </div>
                <div className="st-row">
                  Full repair balance<b>{money(last[2].balance)}</b>
                </div>
                <p>
                  <b>{finding(last).title}.</b> {finding(last).text}
                </p>
                <button className="st-text" onClick={() => go("simulator")}>
                  Edit scenario
                  <ArrowRight />
                </button>
              </div>
              <div>
                <label>
                  Final recommendation
                  <select
                    value={review}
                    onChange={(e) => {
                      decide(e.target.value as Review);
                      notify("");
                    }}
                  >
                    {choices.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </label>
                <p>{recommendations[review]}</p>
                <p className="st-note">
                  {votes.length
                    ? "Includes your results from " +
                      votes.length +
                      (votes.length === 1
                        ? " practice round."
                        : " practice rounds.")
                    : "Optional practice score omitted until you pick a test."}{" "}
                  This report is a local exercise. It cannot change a real
                  release decision.
                </p>
                <button
                  disabled={saving}
                  className="st-primary"
                  onClick={download}
                >
                  <Download />
                  {saving ? "Preparing…" : "Download PDF"}
                </button>
                <div role="status">{message && <p>{message}</p>}</div>
              </div>
            </div>
          </>
        )}
      </div>
      {!offline && (
        <div
          role="navigation"
          className="st-links"
          aria-label="Full application"
        >
          <span>Explore</span>
          {[
            ["Release signals", "/signals"],
            ["AI trials", "/trials"],
            ["Benchmarks", "/benchmarks"],
            ["GitHub evidence", "/source"],
            ["AI arena", "/arena"],
            ["Engineering lab", "/engineering"],
            ["Evidence lab", "/lab"],
          ].map(([title, url]) => (
            <a href={url} key={url}>
              {title}
              <ArrowUpRight />
            </a>
          ))}
        </div>
      )}
      <dialog
        className="st-reset st-intro"
        aria-labelledby="st-guide-title"
        ref={guide}
      >
        <Introduction
          choice={choice !== null}
          close={() => guide.current?.close()}
          start={(id) => {
            chooseRole(id);
            guide.current?.close();
            go(choice ? id : "decision");
            window.scrollTo(0, 0);
          }}
        />
      </dialog>
      <dialog className="st-reset" ref={reset} aria-labelledby="reset-title">
        <h2 id="reset-title">Restart the tour?</h2>
        <p>
          This clears your vote, scenario and challenge results in this tab.
          Downloaded reports stay on your device.
        </p>
        <div className="st-row">
          <button autoFocus onClick={() => reset.current?.close()}>
            Keep exploring
          </button>
          <button className="st-primary" onClick={restart}>
            Reset tour
          </button>
        </div>
      </dialog>
    </main>
  );
}
