import { useState } from "react";
import { usd } from "../release";
import { type Archive, type Reading, Intro, Table, labels } from "./shared";

type Grade = {
  method: string;
  selection: string | null;
  line: number | null;
  citation: "Supported" | "Priority only" | "Rejected" | "Unscored";
  state: string;
  failed_fields: string[] | null;
  credited: boolean;
};

export type StudyAudit = {
  fixture: string;
  new_model_requests: number;
  original_usage: Record<
    string,
    {
      trials: number;
      requests: number;
      retries: number;
      reused: number;
      timed_trials: number;
    }
  >;
  original_grades: { case: number; grades: Grade[] }[];
  corrected_discoveries: Record<string, number>;
  changes: {
    case: number;
    controls: {
      test: string;
      input: { amount: number };
      v4: Reading;
      "v4.1": Reading;
    }[];
  }[];
};

const selectors: Record<string, { name: string; short: string }> = {
  rules: { name: "Rules", short: "Rules" },
  "qwen2.5-coder:3b": { name: "Qwen2.5 Coder 3B", short: "3B" },
  "qwen3.5:27b": { name: "Qwen3.5 27B", short: "27B" },
};

function exposed(grade: Grade) {
  return Boolean(grade.failed_fields?.length);
}

export function foundBy(audit: StudyAudit, id: number) {
  const row = audit.original_grades.find((r) => r.case === id);
  if (!row) return "No grades";
  return row.grades
    .filter(exposed)
    .map(
      (g) =>
        (selectors[g.method]?.short ?? g.method) +
        (g.credited ? "" : " (no credit)"),
    )
    .join(" · ");
}

function Score({ count, total }: { count: number; total: number }) {
  return (
    <td>
      <div className="rl-score">
        <span aria-hidden="true">
          <i style={{ width: `${(100 * count) / total}%` }} />
        </span>
        <strong>
          {count} / {total}
        </strong>
      </div>
    </td>
  );
}

export function SelectionOutcomes({ data }: { data: Archive }) {
  // Only the direct methods have per-case grades. The two replay strategies
  // retain their original credits in the detailed strategy comparison.
  const grades = data.audit.original_grades.flatMap((r) => r.grades);
  const methods = [...new Set(grades.map((g) => g.method))];
  return (
    <table className="rl-bars" aria-label="First test outcomes">
      <thead>
        <tr>
          <th scope="col">Selected by</th>
          <th scope="col">Defects exposed</th>
          <th scope="col">Credited discoveries</th>
        </tr>
      </thead>
      <tbody>
        {methods.map((name) => {
          const picks = grades.filter((g) => g.method === name);
          return (
            <tr key={name}>
              <th scope="row">{selectors[name]?.name ?? name}</th>
              <Score
                count={picks.filter(exposed).length}
                total={data.study.defects}
              />
              <Score
                count={picks.filter((g) => g.credited).length}
                total={data.study.defects}
              />
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function catalogResult(fields: Grade["failed_fields"]) {
  if (fields === null) return "Not evaluated";
  return fields.length ? "Failed · " + fields.join(", ") : "Passed";
}

export function GradeInspector({ audit }: { audit: StudyAudit }) {
  const [id, select] = useState(3);
  const selected = audit.original_grades.find((r) => r.case === id);
  return (
    <section className="rl-pad">
      <Intro over="Selection and scoring" title="Why did a suggestion count?">
        Rules could choose by priority alone. A model needed a related source
        line. A failing test earns credit only when the study accepted the
        selection. Rejected answers still used the single opportunity.
      </Intro>
      <div className="rl-tools">
        <select
          value={id}
          aria-label="Inspect scoring for case"
          onChange={(event) => select(Number(event.target.value))}
        >
          {audit.original_grades.map((r) => (
            <option key={r.case} value={r.case}>
              Case {r.case}
            </option>
          ))}
        </select>
        <button
          className="rl-light"
          aria-pressed={id === 3}
          onClick={() => select(3)}
        >
          Same test, different citations
        </button>
        <button
          className="rl-light"
          aria-pressed={id === 14}
          onClick={() => select(14)}
        >
          A useful test rejected
        </button>
      </div>
      {selected && (
        <Table
          titles={[
            "Reviewer",
            "Test",
            "Citation",
            "Study decision",
            "Catalog replay",
            "Credited",
          ]}
          rows={selected.grades.map((r) => [
            labels[r.method] || r.method,
            r.selection || "—",
            r.line === null ? r.citation : r.citation + " · L" + r.line,
            r.state,
            catalogResult(r.failed_fields),
            r.credited ? "Yes" : "No",
          ])}
        />
      )}
      <p aria-live="polite">
        {id === 3
          ? "Case 3 · Both rules and 3B chose the exact-balance test. The rules used priority alone. The model cited an unrelated line. The test passed."
          : id === 14
            ? "Case 14 · The 27B suggestion would expose the balance mismatch. Its citation failed validation, so it earned no credit."
            : "Case " +
              id +
              " · Catalog outcomes come from separate API checks. Inspecting a rejected pick leaves the sealed score unchanged."}
      </p>
    </section>
  );
}

export function ReplayComparison({ data }: { data: Archive }) {
  const { audit, study } = data;
  const same = study.methods.every(
    (m) => m.discoveries === audit.corrected_discoveries[m.name],
  );
  return (
    <details>
      <summary>
        {audit.fixture} control · Separating overdrafts from retries
      </summary>
      <p>
        Cases {audit.changes.map((c) => c.case).join(", ")} also credited an
        eligible payment on retry in v4. The revised fixture admits a true
        overdraft once while reconciling an existing debit. The study above
        retains the original scores.
      </p>
      <Table
        titles={[
          "Case",
          "Payment",
          "Expected",
          "v4 balance",
          "v4.1 balance",
          "v4.1 check",
        ]}
        rows={audit.changes.flatMap((row) =>
          row.controls.map((control) => [
            "#" + row.case,
            usd(control.input.amount),
            usd(control.v4.expected.balance),
            usd(control.v4.actual.balance),
            usd(control["v4.1"].actual.balance),
            control["v4.1"].outcome,
          ]),
        )}
      />
      <p>
        The $1,000 retry now settles once. The extra cent still exposes the
        deliberately seeded overdraft.{" "}
        {same
          ? "All five discovery totals stayed the same."
          : "Discovery totals changed. See the replay file."}{" "}
        {audit.new_model_requests} new model requests. This comparison reuses
        the original answers.
      </p>
    </details>
  );
}

export function UsageTable({ data }: { data: Archive }) {
  return (
    <>
      <Table
        titles={[
          "Method",
          "Trials",
          "Generation requests",
          "Retries",
          "Reused replies",
        ]}
        rows={data.study.methods.map(({ name }) => {
          const r = data.audit.original_usage[name];
          return [
            labels[name] || name,
            r.trials,
            r.requests,
            r.retries,
            r.reused,
          ];
        })}
      />
      <p>
        Request counts include retries. Both combined strategies reuse the
        recorded 27B answers, including rejected responses.
      </p>
    </>
  );
}
