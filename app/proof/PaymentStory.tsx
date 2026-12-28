"use client";

import { useState } from "react";
import { ArrowLeft, ArrowRight, RotateCcw } from "lucide-react";
import evidence from "../../evaluation/launch/payment-focus.json";
import { money, parseCents, replay } from "../studio/model";

// Model the intended amount and the same lost replies with duplicate protection.
const safePath = replay(
  {
    amount: parseCents(evidence.after.input)!,
    lost: evidence.after.rows.length - 1,
    retry: true,
  },
  "repaired",
).slice(1);

const labels = {
  before: "Before fix",
  after: "After fix",
  safe: "Safe",
} as const;

const outcomes: Record<string, string> = {
  "504": "No reply",
  "200": "Confirmed",
  "409": "Rejected",
};

const places: Record<string, string> = {
  panel: "Panel",
  payment: "Payment field",
};

function Column({
  variant,
  index,
}: {
  variant: keyof typeof labels;
  index: number;
}) {
  const run = variant === "before" ? evidence.before : evidence.after;
  const safe = variant === "safe" ? safePath[index] : null;
  const row = run.rows[index];
  const status = safe?.status ?? row.status;
  const debits =
    safe?.debits ??
    run.rows.slice(0, index + 1).filter((r) => r.status !== "409").length;
  return (
    <article className={safe ? "" : "pc-risk"}>
      <h3 className="pc-eyebrow">{labels[variant]}</h3>
      <div className="pfocus-value">
        {safe ? money(safe.balance) : row.balance}
      </div>
      <strong className="pfocus-count">
        {debits} {debits === 1 ? "debit" : "debits"}
      </strong>
      <div className="pfocus-status">
        <b>{status}</b> {outcomes[status]}
      </div>
      <dl>
        <dt>Payment</dt>
        <dd>${run.input}</dd>
        <dt>Focus order</dt>
        <dd>{run.focus.map((key) => places[key]).join(" → ")}</dd>
      </dl>
    </article>
  );
}

export function PaymentStory({ offline = false }: { offline?: boolean }) {
  const count = evidence.after.rows.length;
  const [index, show] = useState(count - 1);
  const final = index === count - 1;
  return (
    <main
      className="pc pfocus"
      data-exercise="payment-focus"
      tabIndex={-1}
      aria-labelledby="pfocus-title"
    >
      <div className="pc-top">
        <a href={offline ? "#engineering" : "/proof"}>
          <ArrowLeft aria-hidden="true" size={16} /> Evidence center
        </a>
        <a href={offline ? "#simulator" : "/studio#simulator"}>
          Try the simulator <ArrowRight aria-hidden="true" size={16} />
        </a>
      </div>
      <header className="pc-hero">
        <span>WebKit · Synthetic payment</span>
        <h1 id="pfocus-title">Where did my $333.33 go?</h1>
        <p>
          I typed $333.33. WebKit kept $25 when focus moved. Each run starts at
          $1,000.
        </p>
      </header>
      <section className="pc-sheet" aria-labelledby="pfocus-replay">
        <div className="pc-eyebrow">Recorded replay · WebKit</div>
        <h2 id="pfocus-replay">One payment, four attempts</h2>
        <p>
          Three replies go missing. The faulty provider tries to charge on every
          retry, even after the input fix. The safe provider charges once.
        </p>
        <div className="pc-group" role="group" aria-label="Choose a request">
          {evidence.after.rows.map((_, i) => (
            <button key={i} aria-pressed={index === i} onClick={() => show(i)}>
              Request {i + 1}
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true">
          <div className="pfocus-comparison">
            <Column variant="before" index={index} />
            <Column variant="after" index={index} />
            <Column variant="safe" index={index} />
          </div>
          <p>
            <b>Request {index + 1}.</b>{" "}
            {final
              ? "Four $25 debits leave $900. Three $333.33 debits leave one cent, so the fourth attempt fails for insufficient funds. The safe provider confirms the original debit."
              : index === 0
                ? "The first debit succeeds. The missing confirmation prompts another attempt."
                : "The faulty provider posts another debit. The safe provider recognizes the same payment ID and skips the duplicate charge."}
          </p>
        </div>
        <button className="pc-next" onClick={() => show((index + 1) % count)}>
          {final ? (
            <>
              <RotateCcw size={16} aria-hidden="true" /> Start with request 1
            </>
          ) : (
            <>
              Next request <ArrowRight size={16} aria-hidden="true" />
            </>
          )}
        </button>
      </section>
      <section className="pc-sheet">
        <h2>Why one cent is a passing test</h2>
        <p>
          The test checks that the simulator used my edit. The first two columns
          replay the recorded WebKit runs. The safe column models the corrected
          input with duplicate protection. One $333.33 payment leaves{" "}
          <b>{evidence.after.settled}</b>.
        </p>
        <h2>The repair</h2>
        <p>
          I selected the field as soon as it appeared. An animation frame then
          moved focus back to the panel before typing began. I changed
          navigation to render and focus the panel in the same turn. The field
          now keeps focus when selected.
        </p>
        <details>
          <summary>Reproduce both runs locally</summary>
          <code className="pc-hash">node scripts/focus_replay.cjs</code>
          <p>
            From the source folder with dependencies and Playwright browsers
            installed, the command builds two temporary copies of the simulator.
            It restores the delayed focus in one copy and checks both against
            the recorded observations. See docs/FOCUS15.md for the complete
            protocol.
          </p>
          <p>
            This controlled sequence reproduces one failure mode. It does not
            measure how often real users encounter it.
          </p>
        </details>
        <div className="pc-links">
          <a href={offline ? "#regression-story" : "/regression-story"}>
            Separate investigation · two hosted timeouts
            <ArrowRight size={16} aria-hidden="true" />
          </a>
        </div>
      </section>
    </main>
  );
}
