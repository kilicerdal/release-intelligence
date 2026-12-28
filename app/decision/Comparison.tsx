import { useState } from "react";
import { ArrowRight, CheckCircle2, XCircle } from "lucide-react";
import { usd } from "../release";
import { baseline, policies, sum } from "./replay";

const examples = ["Overpayment", "Valid split", "One cent over"];
export function Comparison({ live }: { live: () => void }) {
  const [choice, choose] = useState(1);
  const row = baseline[choice];
  return (
    <>
      <section className="sc-lead">
        <div>
          <span className="dc-kicker">Policy comparison · Three controls</span>
          <h2>Does a fix still pay what we owe?</h2>
          <p>
            Refusing every second request prevents an overpayment. It also
            withholds a legitimate refund. Test both sides of the $100 limit.
          </p>
        </div>
        <button onClick={live}>
          Verify live <ArrowRight />
        </button>
      </section>
      <section className="dc-card sc-compare">
        <div
          className="sc-examples"
          role="group"
          aria-label="Choose a refund scenario"
        >
          {baseline.map((r, i) => (
            <button
              key={i}
              aria-pressed={choice === i}
              onClick={() => choose(i)}
            >
              {examples[i]}
              <span>{r.input.requests.map(usd).join(" + ")}</span>
            </button>
          ))}
        </div>
        <div aria-live="polite">
          <div className="sc-expect">
            <span>Expected posting · {row.expected.map(usd).join(" + ")}</span>
            <b>{usd(sum(row.expected))} total</b>
          </div>
          <div className="sc-cards">
            {policies.map((p, i) => {
              const r = p.results[choice];
              return (
                <div className="sc-policy" data-ok={r.match} key={p.name}>
                  <span className="dc-kicker">
                    0{i + 1} · {p.matched} of 3 controls
                  </span>
                  <h3>{p.name}</h3>
                  <p>{p.rule}</p>
                  <div className="sc-total">{usd(sum(r.posted))}</div>
                  <span>{r.posted.map(usd).join(" + ")} posted</span>
                  <strong>
                    {r.match ? (
                      <>
                        <CheckCircle2 />
                        Matches this case
                      </>
                    ) : (
                      <>
                        <XCircle />
                        {r.delta > 0
                          ? usd(sum(r.posted) - row.input.cap) + " over limit"
                          : usd(-r.delta) + " missing"}
                      </>
                    )}
                  </strong>
                </div>
              );
            })}
          </div>
        </div>
        <p className="sc-caption">
          The original candidate and the shared limit use recorded benchmark
          outcomes. The middle policy simulates keeping only the first credit.
          The shared limit alone matches all three ordered lists.
        </p>
      </section>
    </>
  );
}
