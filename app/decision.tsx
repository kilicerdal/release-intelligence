import { useState } from "react";
import type { Data } from "./assessment";
export function DecisionForm({
  d,
  num,
  onSaved,
}: {
  d: Data;
  num: number;
  onSaved: (report: Data) => void;
}) {
  const [busy, wait] = useState(false),
    [problem, warn] = useState(""),
    [choice, choose] = useState("");
  const latest = d.history[0];
  async function save(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    warn("");
    try {
      const r = await fetch("/api/decisions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...Object.fromEntries(new FormData(e.currentTarget)),
          analysis: d.id,
          previous: latest?.id || 0,
          outcome: choice,
        }),
      });
      if (!r.ok) {
        const detail = (await r.json().catch(() => null))?.detail;
        warn(
          r.status === 409
            ? "The evidence or decision changed. Refresh this run before deciding."
            : r.status === 403
              ? "Reviewer permission required. Sign in with your reviewer account."
              : typeof detail === "string"
                ? detail
                : r.status === 422
                  ? "Check the reviewer name, rationale and required follow-up fields."
                  : "Unable to save. Check the API, then retry.",
        );
        return;
      }
      onSaved(await r.json());
    } catch {
      warn("Unable to confirm save. Refresh the decision log.");
    } finally {
      wait(false);
    }
  }
  return (
    <form onSubmit={save}>
      <small>
        PR #{num} · Run #{d.id} · {d.status}
      </small>
      <h2 id="heading">Record decision</h2>
      <p>
        Record your reasoning in the local decision log. Deployment stays
        separate.
      </p>
      <div className="flex gap-3">
        {["Hold", "Approve"].map((c) => (
          <button
            type="button"
            key={c}
            aria-pressed={c === choice}
            className={choice === c ? "" : "outlineBtn"}
            disabled={busy}
            onClick={() => {
              warn("");
              choose(c);
            }}
          >
            {c}
          </button>
        ))}
      </div>
      <label>
        Reviewer
        <input
          required
          name="reviewer"
          defaultValue={d.viewer.name ?? ""}
          readOnly={!!d.viewer.name}
          minLength={2}
          maxLength={80}
        />
      </label>
      <label>
        {choice === "Approve" && d.status !== "Ready"
          ? "Override rationale"
          : "Rationale"}
        <textarea
          required
          name="rationale"
          minLength={10}
          maxLength={1200}
          placeholder="Explain your decision in at least 10 characters."
        />
      </label>
      {d.assurance &&
        (choice === "Hold" ||
          (choice === "Approve" && d.status !== "Ready")) && (
          <>
            <label>
              Requirement
              <select required name="requirement">
                {d.rows.map((r) => (
                  <option key={r.key} value={r.key}>
                    {r.key} · {r.title}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Follow-up owner
              <input required name="owner" maxLength={80} />
            </label>
            <label>
              Target date
              <input required type="date" name="due" />
            </label>
            {choice === "Hold" && (
              <label>
                Requested proof
                <input
                  required
                  name="followup"
                  minLength={10}
                  maxLength={300}
                />
              </label>
            )}
          </>
        )}
      {choice === "Approve" && d.status !== "Ready" && (
        <div className="override">
          <label>
            Follow-up owner and action
            <input name="followup" required minLength={10} maxLength={300} />
          </label>
          <label>
            <input type="checkbox" name="accept_risk" required /> I accept the
            open risks for run #{d.id}.
          </label>
        </div>
      )}
      {problem && <p role="alert">{problem}</p>}
      <button disabled={!choice || busy}>
        {busy ? "Saving…" : "Save decision"}
      </button>
    </form>
  );
}
