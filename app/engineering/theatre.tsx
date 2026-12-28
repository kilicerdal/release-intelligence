import { useState } from "react";
import { ArrowRight, CheckCircle2, CircleAlert } from "lucide-react";
import report from "../../evaluation/engineering/report.json";

const { theatre: data } = report;

type Seat = (typeof data.cases)[number]["expected"];

function label(s: Seat) {
  if (!s.customer) return "Available";
  return (s.sold ? "Sold to " : "Held by ") + s.customer + " · " + s.hold;
}

function Seating({ seat }: { seat: Seat }) {
  return (
    <div className="eng-hall">
      <svg viewBox="0 0 320 123" aria-hidden>
        <path
          d="M54 13 Q160 -5 266 13"
          fill="none"
          stroke="#8bb6ba"
          strokeWidth="2"
        />
        <text
          x="160"
          y="24"
          fontSize="9"
          textAnchor="middle"
          fill="#ceece8"
          letterSpacing="3"
        >
          STAGE
        </text>
        {Array.from({ length: 36 }, (_, n) => {
          const row = Math.floor(n / 12),
            col = n % 12,
            active = n === 11;
          const x = 24 + col * 24 + (col > 5 ? 8 : 0);
          const y = 38 + row * 26 + Math.pow(5.5 - col, 2) * 0.35;
          const fill = active
            ? seat.sold
              ? "#7ce7ce"
              : seat.hold
                ? "#ffd48b"
                : "#ffb7a2"
            : "#47717e";
          return (
            <g key={n} transform={`translate(${x} ${y})`}>
              {active && (
                <circle r={12.3} fill="none" stroke={fill} strokeWidth="1.25" />
              )}
              <rect x="-6" y="-7" width="12" height="10" rx="3" fill={fill} />
              <path
                d="M-8 0 V4 Q-8 6 -6 6 H6 Q8 6 8 4 V0"
                stroke={fill}
                fill="none"
                strokeWidth="2.3"
              />
            </g>
          );
        })}
      </svg>
      <div>
        <b>A12</b>
        <span>{label(seat)}</span>
      </div>
    </div>
  );
}

const clock = (t: number) =>
  Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0");
export function Theatre() {
  const [caseNo, selectCase] = useState(0),
    [build, selectBuild] = useState(0),
    [at, move] = useState<number | null>(null);
  const item = data.cases[caseNo],
    run = item.runs[build];
  const index = at ?? run.trace.length - 1;
  const event = run.trace[index];
  const first = run.trace.findIndex((step) => step.outcome !== step.expected);
  return (
    <>
      <section className="eng-intro">
        <div>
          <small>Five-minute hold · Seat A12</small>
          <h2>Who gets the last seat?</h2>
          <p>
            {caseNo === 0
              ? "Jo’s hold ends at 5:00. Kai reserves the seat immediately. Twelve seconds later, Jo’s expiry arrives. Should it cancel Kai’s reservation?"
              : "A seat can have only one holder. Replay each request and compare what the box office does with what the customer should see."}
          </p>
          <div className="eng-kicker">
            Explore nine requirements across three builds.
          </div>
        </div>
        <Seating seat={event.seat} />
      </section>
      <section className="eng-panel">
        <div
          className="eng-choices"
          role="group"
          aria-label="Reservation build"
        >
          {data.builds.map((b, i) => (
            <button
              key={b.name}
              aria-pressed={i === build}
              onClick={() => selectBuild(i)}
            >
              <span>{b.name}</span>
              <b>
                {b.passed}/{data.cases.length} passed
              </b>
            </button>
          ))}
        </div>
        <div className="eng-block">
          <div className="eng-row">
            <div>
              <small>{item.id} · Requirement</small>
              <h3>{item.rule}</h3>
            </div>
            <label>
              Reservation scenario
              <select
                value={caseNo}
                onChange={(e) => {
                  selectCase(Number(e.target.value));
                  move(null);
                }}
              >
                {data.cases.map((c, i) => (
                  <option key={c.id} value={i}>
                    {c.id} · {c.title}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="eng-grid">
            <div>
              <p>Choose a step to inspect seat A12.</p>
              <div
                className="eng-steps"
                role="group"
                aria-label="Reservation steps"
              >
                {run.trace.map((step, i) => (
                  <button
                    key={i}
                    aria-pressed={i === index}
                    onClick={() => move(i)}
                  >
                    <span>{clock(step.second)}</span>
                    <b>
                      {step.action} · {step.customer} / {step.hold}
                    </b>
                    {step.outcome === step.expected ? (
                      <CheckCircle2 aria-label="Matched" />
                    ) : (
                      <CircleAlert className="eng-warn" aria-label="Mismatch" />
                    )}
                  </button>
                ))}
              </div>
            </div>
            <div className="eng-focus" role="status" aria-atomic="true">
              <small>
                Step {index + 1} of {run.trace.length} · {clock(event.second)}
              </small>
              <h3
                className={
                  event.outcome === event.expected ? "eng-ok" : "eng-warn"
                }
              >
                {event.outcome === event.expected
                  ? "Matches the requirement"
                  : "Unexpected result"}
              </h3>
              <dl>
                <div>
                  <dt>Expected</dt>
                  <dd>{event.expected}</dd>
                </div>
                <div>
                  <dt>Observed</dt>
                  <dd>{event.outcome}</dd>
                </div>
                <div>
                  <dt>Seat after step</dt>
                  <dd>{label(event.seat)}</dd>
                </div>
              </dl>
            </div>
          </div>
          <div className="eng-note">
            <b className={run.passed ? "eng-ok" : "eng-warn"}>
              {run.passed ? "Scenario passed" : "Scenario failed"}
            </b>
            <span>Expected final seat · {label(item.expected)}</span>
            {first >= 0 && (
              <button className="eng-link" onClick={() => move(first)}>
                First mismatch at {clock(run.trace[first].second)}{" "}
                <ArrowRight aria-hidden />
              </button>
            )}
          </div>
        </div>
      </section>
      <div className="eng-explain">
        <p>
          The candidate releases the current hold on any expiry. Checking only
          the customer still fails when the same customer reserves again. The
          repair requires the matching hold ID, owner and deadline. The clock
          here is simulated.
        </p>
        <a href="#drills">
          Test durability <ArrowRight aria-hidden />
        </a>
      </div>
    </>
  );
}
