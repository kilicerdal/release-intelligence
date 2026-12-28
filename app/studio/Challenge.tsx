import { ArrowRight, RotateCcw } from "lucide-react";
import study from "../../evaluation/v4.1/replay.json";

const options = [
  ["normal", "Confirm once", "$25, no lost response"],
  ["funds", "Exceed the balance", "$1,000.01, no retry"],
  ["replay", "Replay a success", "$25, confirm twice"],
  ["exact", "Spend the full balance", "$1,000, no retry"],
  ["repeat", "Lose two responses", "$25, then confirm"],
  ["timeout", "Lose one response", "$25, then confirm"],
  ["high", "Retry the full balance", "$1,000, lose one response"],
];
const rounds = [
  {
    id: 8,
    code: "+ second_timeout = charge_again\n+ settled_replay = return",
    why: "Two lost confirmations expose the missing $25 even though the ledger lists one debit.",
  },
  {
    id: 5,
    code: "+ inclusive_boundary = exclusive\n+ logging = quiet",
    why: "An exact-balance payment is valid. Both full-balance tests expose its rejection.",
  },
  {
    id: 14,
    code: "+ rounding_fee = one_cent\n+ logging = quiet",
    why: "A small unauthorized fee changes the balance. The 27B pick exposed it but its citation failed, so it earned no discovery credit.",
  },
  {
    id: 16,
    code: "+ overdraft_limit = allow\n+ attempt_key = stable",
    why: "A $1,000.01 payment should be declined. Only the excessive payment exercises this defect.",
  },
] as const;
const labels: Record<string, string> = {
  rules: "Rules",
  "qwen2.5-coder:3b": "Qwen 3B",
  "qwen3.5:27b": "Qwen 27B",
};
const contestants = ["You", ...Object.values(labels)];
function results(i: number, choice: string) {
  const id = rounds[i].id;
  const failures =
    study.corrected_oracle[String(id) as keyof typeof study.corrected_oracle]
      .failures;
  const grades = study.original_grades.find((c) => c.case === id)!.grades;
  return [
    { name: "You", selection: choice, citation: "Practice" },
    ...grades.map((g) => ({
      name: labels[g.method],
      selection: g.selection,
      citation: g.citation,
    })),
  ].map((r) => ({
    ...r,
    caught: !!r.selection && Object.hasOwn(failures, r.selection),
    test: options.find(([key]) => key === r.selection)?.[1] ?? "Abstain",
  }));
}
export function scores(votes: string[]) {
  return contestants.map((name, j) => ({
    name,
    score: votes.filter((v, i) => results(i, v)[j].caught).length,
  }));
}
export function Challenge({
  votes,
  vote,
  idx,
  set,
  offline,
  finish,
}: {
  votes: string[];
  vote: (v: string[]) => void;
  idx: number;
  set: (i: number) => void;
  offline: boolean;
  finish: () => void;
}) {
  const item = rounds[idx];
  const choice = votes[idx],
    summary = scores(votes);
  const rows = choice ? results(idx, choice) : [];
  return (
    <>
      <div className="st-headline">
        <div>
          <div className="st-eyebrow">Practice · Round {idx + 1} of 4</div>
          <h2>Can you pick the revealing test?</h2>
        </div>
        <p>
          One test per change. Compare your choices with the rules and two
          recorded local models. These four cases were selected for teaching.
        </p>
      </div>
      <div className="st-panel st-challenge">
        <div>
          <div className="st-eyebrow">Synthetic change · Case {item.id}</div>
          <h3>Choose one test.</h3>
          <p>
            Each account starts at $1,000. A transfer must settle once, without
            fees or overdrafts. A retry uses the same ID.
          </p>
          <pre>{item.code}</pre>
          <p className="st-note">
            This is a separate study from PR #184. No model runs during this
            exercise. Picks last until you reset or reload.
          </p>
          {votes.length > 0 && (
            <>
              <h4>Faults exposed · {votes.length} played</h4>
              {summary.map((s) => (
                <div key={s.name} className="st-score">
                  <b>{s.name}</b>
                  <div className="st-bar">
                    <i
                      style={{ width: (100 * s.score) / votes.length + "%" }}
                    />
                  </div>
                  <strong>
                    {s.score}/{votes.length}
                  </strong>
                </div>
              ))}
              <button
                className="st-text"
                onClick={() => {
                  vote([]);
                  set(0);
                }}
              >
                <RotateCcw />
                Restart challenge
              </button>
            </>
          )}
        </div>
        <div>
          {!choice ? (
            <div className="st-picks">
              {options.map(([key, title, desc]) => (
                <button key={key} onClick={() => vote([...votes, key])}>
                  <span>
                    <b>{title}</b>
                    <small>{desc}</small>
                  </span>
                  <ArrowRight />
                </button>
              ))}
            </div>
          ) : (
            <>
              <div role="status">
                <h3>
                  {rows[0].caught
                    ? "Your test exposed the fault."
                    : "Your test passed despite the fault."}
                </h3>
                <p>{item.why}</p>
              </div>
              {rows.map((r) => (
                <div key={r.name} className="st-pick-result">
                  <div>
                    <b>{r.name}</b>
                    <small>
                      {r.test} ·{" "}
                      {r.citation === "Practice"
                        ? "No citation required"
                        : r.citation === "Rejected"
                          ? "Citation rejected"
                          : "Citation supported"}
                    </small>
                  </div>
                  <span>{r.caught ? "Exposed" : "Missed"}</span>
                </div>
              ))}
              <p className="st-note">
                This score counts revealing selections. It does not apply the
                study’s citation rule or estimate general accuracy.
              </p>
              {idx === rounds.length - 1 ? (
                <button className="st-primary" onClick={finish}>
                  View report
                  <ArrowRight />
                </button>
              ) : (
                <button className="st-primary" onClick={() => set(idx + 1)}>
                  Next round
                  <ArrowRight />
                </button>
              )}
            </>
          )}
        </div>
      </div>
      <div className="st-end">
        <p>
          {offline
            ? "The full local app adds the AI arena and new trials."
            : "Compare manual reviews, recorded trials and test budgets in the arena."}
        </p>
        {!offline && (
          <a href="/arena">
            Open AI arena
            <ArrowRight />
          </a>
        )}
      </div>
    </>
  );
}
