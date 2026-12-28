import { useState } from "react";
import {
  ArrowRight,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
  Check,
  Search,
} from "lucide-react";
import { css, report, Intro, money, Status } from "./shared";

const { events, hold, releases, culprit, start, seconds } = report.incident;

function Trace({ active }: { active: number }) {
  const xs = (n: number) => 65 + n * 102;
  const top = events[0].actual,
    bottom = Math.min(...events.map((e) => e.actual));
  const ys = (amount: number) => 22 + ((top - amount) / (top - bottom)) * 128;
  const steps = (path: "safe" | "actual") =>
    events
      .map((e, n) =>
        n === 0
          ? "M" + xs(n) + " " + ys(e[path])
          : "H" + xs(n) + "V" + ys(e[path]),
      )
      .join("");
  const point = events[active];
  return (
    <div className={css.chart}>
      <div className={css.legend}>
        <span>
          <i />
          Observed
        </span>
        <span>
          <i />
          Stable key
        </span>
        <span>
          <i />
          Authorization
        </span>
      </div>
      <svg
        viewBox="0 0 620 178"
        role="img"
        aria-label="Available balance by event. The observed balance falls below the $960 authorization after the retry. The stable payment key keeps $975 available."
      >
        {[top, events[1].safe, hold, bottom].map((tick) => (
          <g key={tick}>
            <text x="54" y={ys(tick) + 5} textAnchor="end">
              ${(tick / 100).toLocaleString("en-US")}
            </text>
            <path
              d={"M60 " + ys(tick) + "H608"}
              stroke={tick === hold ? "var(--muted)" : "var(--edge)"}
              strokeDasharray={tick === hold ? "3 4" : "none"}
            />
          </g>
        ))}
        {events.map((item, n) =>
          item.gap > 0 ? (
            <rect
              key={item.time}
              x={xs(n)}
              y={ys(item.safe)}
              width="102"
              height={ys(item.actual) - ys(item.safe)}
              fill="var(--danger)"
              opacity=".09"
            />
          ) : null,
        )}
        <path
          d={steps("actual")}
          stroke="var(--danger)"
          strokeWidth="3"
          fill="none"
        />
        <path
          d={steps("safe")}
          stroke="var(--teal)"
          strokeWidth="3"
          strokeDasharray="7 5"
          fill="none"
        />
        <path
          d={"M" + xs(active) + " 5V162"}
          stroke="var(--ink)"
          strokeDasharray="2 3"
        />
        {events.map((item, n) => (
          <g key={item.time}>
            <circle cx={xs(n)} cy={ys(item.safe)} r="4" fill="var(--teal)" />
            <circle
              cx={xs(n)}
              cy={ys(item.actual)}
              r={active === n ? 7 : 4}
              stroke="var(--danger)"
              strokeWidth="2.5"
              fill="var(--surface)"
            />
          </g>
        ))}
        <circle
          cx={xs(active)}
          cy={ys(point.actual)}
          r="3"
          fill="var(--danger)"
        />
      </svg>
    </div>
  );
}

export function Incident() {
  const [active, move] = useState(3);
  const [selected, select] = useState("");
  const [finding, answer] = useState("");
  const event = events[active];
  const solved = finding === culprit;
  const name = ["Open", "Debit", "Retry", "Card", "Refund", "Close"];
  return (
    <div className={css.split}>
      <section className={css.panel}>
        <Intro kicker="Case P17 · 16 Jun 2026" title="Why was $960 declined?">
          A customer made one $25 payment. The statement closed at $975, yet the
          card authorization failed. Find the first point where the balance went
          wrong.
        </Intro>
        <Trace active={active} />
        <div className={css.events} role="group" aria-label="Balance events">
          {events.map((e, n) => (
            <button
              key={e.time}
              title={e.name}
              aria-pressed={n === active}
              onClick={() => move(n)}
            >
              {name[n]}
              <span>{e.time}</span>
            </button>
          ))}
        </div>
        <div className={css.readout}>
          <button
            className={css.arrow}
            disabled={!active}
            onClick={() => move(active - 1)}
            aria-label="Previous event"
          >
            <ChevronLeft aria-hidden />
          </button>
          <div role="status" aria-atomic="true">
            <div className={css.eventTitle}>
              <b>{event.name}</b>
              <span className={event.gap ? css.loss : css.normal}>
                {money(event.actual)} available
              </span>
            </div>
            <p>{event.detail}</p>
            <p>
              {event.gap
                ? money(event.gap) + " short of the stable-key balance."
                : "Both paths agree."}
            </p>
          </div>
          <button
            className={css.arrow}
            disabled={active === events.length - 1}
            onClick={() => move(active + 1)}
            aria-label="Next event"
          >
            <ChevronRight aria-hidden />
          </button>
        </div>
        <p className={css.note}>
          New York time · Events are equally spaced. The authorization tests
          available funds without posting another debit.
        </p>
      </section>
      <section className={css.panel}>
        <div className={css.between}>
          <small>Investigation</small>
          <button
            className={css.reset}
            onClick={() => {
              move(3);
              select("");
              answer("");
            }}
          >
            <RotateCcw aria-hidden />
            Reset
          </button>
        </div>
        <h3 className={css.question}>Which release introduced the failure?</h3>
        <p>Compare each deployment with the first unexplained debit.</p>
        <div role="group" aria-label="Release candidates" className={css.picks}>
          {releases.map((r) => (
            <button
              key={r.build}
              aria-pressed={selected === r.build}
              onClick={() => {
                select(r.build);
                answer("");
              }}
            >
              <span className={css.marker}>
                {selected === r.build && <Check aria-hidden />}
              </span>
              <span>
                <span className={css.between}>
                  <b>{r.build}</b>
                  <time>{r.time}</time>
                </span>
                <span>{r.change}</span>
              </span>
            </button>
          ))}
        </div>
        <button
          className={css.primary}
          disabled={!selected}
          onClick={() => answer(selected)}
        >
          <Search aria-hidden />
          Check finding
        </button>
        <div role="status" aria-atomic="true">
          {finding && (
            <div className={css.answer}>
              <Status passed={solved}>
                {solved
                  ? culprit + " introduced the duplicate"
                  : finding + " doesn't explain the timing"}
              </Status>
              <p>
                {solved
                  ? "At " +
                    start +
                    " the retry used a new key. The second debit lasted " +
                    seconds / 60 +
                    " minutes and blocked the authorization. The reversal hid it at close."
                  : finding === releases[0].build
                    ? "Automatic retries already worked with the original stable key. Check the key used for the second debit."
                    : "The receipt change arrived after the second debit. Compare the retry time with the release history."}
              </p>
            </div>
          )}
        </div>
        {solved && (
          <a className={css.follow} href="#rollout">
            Inspect both changes <ArrowRight aria-hidden />
          </a>
        )}
      </section>
    </div>
  );
}
