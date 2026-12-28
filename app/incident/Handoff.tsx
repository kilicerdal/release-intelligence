import { useState } from "react";
import {
  Download,
  BriefcaseBusiness,
  CodeXml,
  ClipboardCheck,
} from "lucide-react";
import data from "../../evaluation/v8.0/rollout.json";
import {
  type Decision,
  probes,
  detects,
  stages,
  trace,
  full,
  warning,
  repaired,
  candidate,
  usd,
  count,
  credits,
  alternatives,
  consequence,
  scenario,
  impact,
  requests,
  save,
} from "./model";

type Review = {
  decision: Decision;
  step: number;
  picks: number[];
  requested: number | null;
  alt: number;
};
const audiences = [
  ["Executive", BriefcaseBusiness],
  ["Engineering", CodeXml],
  ["QA", ClipboardCheck],
] as const;
type Audience = (typeof audiences)[number][0];

function report(
  { decision, step, picks, requested, alt }: Review,
  audience: Audience,
) {
  const chosen = consequence(decision);
  const alternative = chosen && { label: alternatives[alt], ...scenario(alt) };
  const selected = picks.map((i) => probes[i]);
  const catches = detects(picks);
  const diagnostic =
    decision === "Request a test"
      ? requested === null
        ? "Additional check pending."
        : probes[requested] +
          (detects([requested])
            ? " detected the defect."
            : " missed the defect.")
      : null;
  const decisionText = decision || "No decision recorded";
  const next = !decision
    ? "Choose a release decision before attributing any customer impact."
    : decision === "Approve release"
      ? "Stop this rollout. Reconcile excess credits by order before considering the repair."
      : decision === "Request a test" && requested === null
        ? "Keep the release on hold and run the requested check."
        : "Keep the candidate on hold. Require a passing replay with overlapping refunds before reconsidering.";
  const headline = chosen
    ? impact(chosen)
    : "Customer impact is unassigned. The replay below is a simulation.";
  const focus = {
    Executive: [
      "Business risk",
      "All " +
        full.cohorts[1].exposed +
        " concurrent orders diverged in the candidate replay, even though " +
        ((1 - full.differences / full.exposed) * 100).toFixed(1) +
        "% of orders matched overall. A rollback stops future errors but leaves existing credits intact.",
      "Pause at the first mismatch. Ask for the corrected order journal and a second recovery pass with no duplicate entries.",
    ],
    Engineering: [
      "Failure mechanism",
      "Order " +
        trace.id +
        " received requests for " +
        requests +
        " against " +
        usd(trace.original) +
        ". Each worker used the same starting balance. The repair serializes the writes and checks remaining funds again.",
      ...(["candidate", "repair", "oracle"] as const).map(
        (key) =>
          key.toUpperCase() +
          " · HTTP " +
          trace[key].statuses.join(" → ") +
          " · postings " +
          trace[key].postings.map(usd).join(" + ") +
          " · credited " +
          usd(credits(trace[key])),
      ),
      "Run ./ri investigate PAYMENT-482 and ./ri verify --repair PAYMENT-482. Compare the ordered responses and credits against the independent oracle.",
    ],
    QA: [
      "Regression plan",
      "Reproduce " +
        requests +
        " on a " +
        usd(trace.original) +
        " payment. Require HTTP " +
        trace.oracle.statuses.join(" then ") +
        " and exactly " +
        trace.oracle.postings.map(usd).join(", ") +
        " posted. Reject duplicate or missing credits.",
      "Control · " +
        usd(trace.requests[0]) +
        " plus " +
        usd(trace.original - trace.requests[0]) +
        " must both post. Repeat reconciliation and check that no new correction appears.",
      "Run ./ri promote --case 1 and execute the generated test against the candidate and repair. Expect failure on the candidate and success after repair.",
    ],
  }[audience];
  const markdown =
    [
      "# Release Intelligence · " + audience + " handoff",
      "PAYMENT-482 · Synthetic exercise · Last stage viewed · " + stages[step],
      "## Decision · " + decisionText,
      headline,
      ...(diagnostic ? [diagnostic] : []),
      "## Recommended action",
      next,
      "## " + focus[0],
      ...focus.slice(1),
      "## Selected replay checks",
      selected.join(", ") || "None",
      catches
        ? "The current selection detects the defect."
        : "The current selection misses the defect.",
      "## Paired replay · simulated independently of the decision",
      count(full.exposed) +
        " orders · " +
        full.differences +
        " differences on candidate · " +
        repaired.differences +
        " after repair. The " +
        warning.percent +
        "% wave includes the first divergence at order " +
        candidate.firstDivergence +
        ".",
      ...(alternative
        ? [
            "## Hypothetical alternative · " + alternative.label,
            impact(alternative),
          ]
        : []),
      "## Scope",
      "Synthetic order stream with a fixed interleaving. No production traffic or deployment authority. Reproduce with ./ri metrics and compare evaluation/v8.4/rollout-metrics.json.",
    ].join("\n\n") + "\n";
  return {
    headline,
    next,
    focus,
    decisionText,
    markdown,
    evidence: {
      ...data,
      trace,
      review: {
        scenario: "PAYMENT-482",
        synthetic: true,
        audience,
        decision: decision || null,
        lastStage: stages[step],
        diagnostic,
        selected,
        detectsDefect: catches,
        customerImpact: chosen,
        hypotheticalAlternative: alternative,
        recommendedAction: next,
      },
    },
  };
}

export function Handoff(review: Review) {
  const [audience, choose] = useState<Audience>("Engineering");
  const result = report(review, audience);
  const stem = "incident-482-" + audience.toLowerCase();
  return (
    <section className="ir-panel ir-handoff">
      <div className="ir-tag">PAYMENT-482 · Synthetic exercise</div>
      <h1>From incident to regression.</h1>
      <div className="ir-actions" role="group" aria-label="Report audience">
        {audiences.map(([name, Icon]) => (
          <button
            key={name}
            aria-pressed={audience === name}
            onClick={() => choose(name)}
          >
            <Icon /> {name}
          </button>
        ))}
      </div>
      <div className="ir-summary" aria-live="polite">
        <div>
          <div className="ir-tag">
            {audience} handoff · {stages[review.step]}
          </div>
          <h2>{result.decisionText}</h2>
          <p>{result.headline}</p>
          {result.evidence.review.diagnostic && (
            <p>{result.evidence.review.diagnostic}</p>
          )}
          {review.decision ? (
            <b>{result.next}</b>
          ) : (
            <a href="#incident">Make a release decision →</a>
          )}
        </div>
        <div>
          <div className="ir-tag">Paired replay</div>
          <h2>{result.focus[0]}</h2>
          <p>{result.focus[1]}</p>
        </div>
      </div>
      <div className="ir-actions">
        <button
          className="ir-primary"
          onClick={() => save(stem + ".md", result.markdown)}
        >
          <Download size={16} /> Download report
        </button>
        <button
          onClick={() =>
            save(
              stem + ".json",
              JSON.stringify(result.evidence, null, 2) + "\n",
            )
          }
        >
          Export evidence
        </button>
      </div>
      <details>
        <summary>Preview handoff</summary>
        <pre>{result.markdown}</pre>
      </details>
      <div className="ir-note">
        <b>Promote a regression</b>
        <p>
          Run <code>./ri promote --case 1</code> in the repository. The
          generated test checks the response sequence and ordered credits
          against the same order.
        </p>
      </div>
    </section>
  );
}
