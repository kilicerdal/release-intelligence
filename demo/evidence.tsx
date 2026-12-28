import { useState } from "react";
import { ArrowRight, CheckCircle2, CircleAlert, RotateCcw } from "lucide-react";
import type study from "../evaluation/v12/challenge/report.json";
import { baseline, policies, sum } from "../app/decision/replay";
import { usd } from "../app/incident/model";

// The single receipt is extracted by scripts/studio.cjs during bundling.
declare const PORTABLE_BILL: (typeof study.rows)[number];
const bill = PORTABLE_BILL;
const examples = ["Overpayment", "Valid split", "One cent over"];
const describe = (amounts: number[]) => amounts.map(usd).join(" + ");

function Repairs() {
  const [selected, choose] = useState(1);
  const { input, expected } = baseline[selected];
  return (
    <>
      <div className="ir-tag">PAYMENT-482 · Three controls</div>
      <h1>Which repair still pays the customer?</h1>
      <p>
        Both requests draw on one {usd(input.cap)} payment. A request must fit
        the remaining balance in full. Change the second amount and compare the
        credits that post, in order.
      </p>
      <section className="px-board" aria-label="Repair comparison">
        <div className="px-examples" role="group" aria-label="Refund scenario">
          {baseline.map(({ input }, i) => (
            <button
              key={i}
              aria-pressed={selected === i}
              onClick={() => choose(i)}
            >
              {examples[i]}
              <span>{describe(input.requests)}</span>
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true">
          <div className="px-limit">
            <span>Expected credits · {describe(expected)}</span>
            <strong>{usd(sum(expected))} total</strong>
          </div>
          <div className="px-policies">
            {policies.map((policy) => {
              const result = policy.results[selected];
              const total = sum(result.posted);
              return (
                <section
                  key={policy.name}
                  className="px-policy"
                  data-match={result.match}
                >
                  <div className="ir-tag">
                    Matches {policy.matched} of {baseline.length} controls
                  </div>
                  <h2>{policy.name}</h2>
                  <p>{policy.rule}</p>
                  <b className="px-amount">{usd(total)}</b>
                  <span>{describe(result.posted)} posted</span>
                  <strong className="px-match">
                    {result.match ? (
                      <>
                        <CheckCircle2 size={18} /> Matches this case
                      </>
                    ) : (
                      <>
                        <CircleAlert size={18} />
                        {total > input.cap
                          ? usd(total - input.cap) + " over limit"
                          : usd(-result.delta) + " missing"}
                      </>
                    )}
                  </strong>
                </section>
              );
            })}
          </div>
          <p className="px-note">
            {
              [
                "Both repairs stop the excess. Try the valid split to see which one pays the full amount owed.",
                "Rejecting every second credit withholds a valid $40.00. Now raise the request by one cent.",
                "The $40.01 request exceeds the balance by one cent. The whole request must be refused.",
              ][selected]
            }
          </p>
        </div>
      </section>
      <p className="px-source">
        The candidate and shared limit use recorded benchmark results. Blanket
        rejection simulates posting only the first credit.
      </p>
    </>
  );
}

function Audit() {
  const [shown, reveal] = useState(1);
  const done = shown === bill.steps.length;
  const delta = bill.independent - bill.observed;
  return (
    <>
      <div className="ir-tag">Independent check · Utilities</div>
      <h1>Do matching amounts prove the bill?</h1>
      <p>
        The program, its test and the model agree on one charge. Follow the
        pricing rule to see whether the recommendation holds up.
      </p>
      <div className="px-audit">
        <section className="px-board">
          <div className="ir-tag">
            Receipt {bill.id} · {bill.inputs}
          </div>
          <h2>Recorded evidence</h2>
          <p>{bill.rule}</p>
          <dl>
            {[
              ["Program", usd(bill.observed)],
              ["Test expects", usd(bill.asserted)],
              ["Model · " + bill.action, usd(bill.calculated)],
              ["Agreement check", bill.before],
            ].map(([label, amount]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{amount}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section className="px-calc">
          <div className="ir-tag">
            Calculation · Step {shown} of {bill.steps.length}
          </div>
          <h2>Rebuild the charge</h2>
          <div aria-live="polite">
            <ol>
              {bill.steps.slice(0, shown).map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ol>
            {done && (
              <div className="px-answer">
                <div>
                  <b className="px-amount">{usd(bill.independent)}</b>
                  <strong>
                    {bill.before} → {bill.after}
                  </strong>
                </div>
                <p>
                  Unit 51 belongs in the 11¢ tier. Charging 7¢ for that one unit
                  left {usd(delta)} off the bill. Send the charge for review.
                </p>
              </div>
            )}
          </div>
          <button
            className="px-action"
            onClick={() => reveal(done ? 1 : shown + 1)}
          >
            {done ? "Replay calculation" : "Next calculation step"}
            {done ? <RotateCcw size={16} /> : <ArrowRight size={16} />}
          </button>
        </section>
      </div>
      <p className="px-source">
        This example uses the first recorded local Qwen 3.5 27B reply for{" "}
        {bill.id}. No model runs here. The recommendation cannot approve a
        release.
      </p>
    </>
  );
}

export function Exercise({ view }: { view: "compare" | "counsel" }) {
  return (
    <main className="ir px" tabIndex={-1} data-exercise={view}>
      {view === "compare" ? <Repairs /> : <Audit />}
      <footer>
        <span>
          <CircleAlert size={15} /> Synthetic evidence · Offline replay
        </span>
        {view === "compare" ? (
          <a href="#counsel">Audit the AI recommendation →</a>
        ) : (
          <a href="#ai-challenge">Try AI vs. rules →</a>
        )}
      </footer>
    </main>
  );
}
