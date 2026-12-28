import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useReport, Waiting } from "../release";
import { type Proof, useAction, Save } from "./shared";
type Receipt = {
  reviewer: string;
  rationale: string;
  decision: string;
  receipt: string;
  at: string;
};
export function SignOff({ proof }: { proof: Proof }) {
  const {
    data: viewer,
    error: problem,
    reload,
  } = useReport<{ name: string | null; review: boolean }>("lab/viewer");
  const [reviewer, set] = useState(""),
    [rationale, write] = useState(""),
    [decision, choose] = useState("Hold candidate"),
    [result, show] = useState<Receipt>();
  const { busy, error, call } = useAction();
  if (!viewer || problem) return <Waiting message={problem} retry={reload} />;
  if (!viewer.review)
    return (
      <section className="rl-pad">
        <h3>Read-only review</h3>
        <p>
          You can inspect this replay and download the evidence. Creating a
          practice receipt requires reviewer access.
        </p>
      </section>
    );
  return (
    <section className="rl-pad">
      <details>
        <summary>Human review · Create a practice receipt</summary>
        <p>
          The API repeats the experiment and checks the artifact before
          recording your choice in a downloadable file. This leaves the release
          queue unchanged.
        </p>
        {!result ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              call<Receipt>(
                "receipt",
                {
                  case: proof.case,
                  scenario: proof.input,
                  artifact: proof.artifact,
                  reviewer: viewer.name ? undefined : reviewer.trim(),
                  rationale,
                  decision,
                },
                show,
              );
            }}
          >
            <div className="rl-two">
              <label>
                {viewer.name ? "Signed-in reviewer" : "Fictional reviewer"}
                <input
                  required
                  minLength={2}
                  maxLength={60}
                  value={viewer.name ?? reviewer}
                  readOnly={!!viewer.name}
                  onChange={(e) => set(e.target.value)}
                />
              </label>
              <label>
                Practice decision
                <select
                  value={decision}
                  onChange={(e) => choose(e.target.value)}
                >
                  <option>Hold candidate</option>
                  <option>Request evidence</option>
                  <option disabled={!proof.reproduced}>
                    Accept repair for tested scenario
                  </option>
                </select>
              </label>
            </div>
            <label>
              Decision rationale
              <textarea
                required
                minLength={12}
                maxLength={500}
                value={rationale}
                onChange={(e) => write(e.target.value)}
              />
            </label>
            <button
              disabled={
                busy ||
                (!viewer.name && reviewer.trim().length < 2) ||
                rationale.trim().length < 12
              }
            >
              <ShieldCheck />
              Verify and create receipt
            </button>
            {error}
          </form>
        ) : (
          <div role="status">
            <h3>
              {result.decision} · {result.reviewer}
            </h3>
            <p>{result.rationale}</p>
            <p className="rl-hash">Receipt · {result.receipt}</p>
            <Save
              data={result}
              name="practice-review.json"
              caption="Download receipt"
            />
          </div>
        )}
      </details>
    </section>
  );
}
