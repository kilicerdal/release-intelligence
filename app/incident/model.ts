import selections from "../../evaluation/v8.0/probes.json";
import data from "../../evaluation/v8.0/rollout.json";
import metrics from "../../evaluation/v8.4/rollout-metrics.json";
export const { trace } = metrics;
export const { candidate, repair, challenge } = data;
export const stages = ["Decision", "Trace", "Repair", "Recovery"];
export const decisions = [
  "Approve release",
  "Investigate",
  "Request a test",
  "Block release",
] as const;
export type Decision = (typeof decisions)[number] | "";
export const probes = selections.map((item) => item.label);
export const originalPicks = [0, 1, 2];
export function detects(picks: number[]) {
  return picks.some((i) => selections[i].failed);
}
export function usd(n: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
  }).format(n / 100);
}
export function save(name: string, body: string) {
  const kind = name.endsWith(".json") ? "application/json" : "text/markdown";
  const url = URL.createObjectURL(
    new Blob([body], { type: kind + ";charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.download = name;
  a.href = url;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

export const full = candidate.waves.at(-1)!;
export const repaired = repair.waves.at(-1)!;
export const warning = candidate.waves.find((w) => w.differences > 0)!;
export const alternatives = [
  "Approve at 100%",
  "Pause at " + warning.percent + "%",
  "Hold for a replay",
] as const;

// Candidate replay and the reviewer's simulated customer exposure are distinct.
// A blank choice has no outcome, even though the replay can be inspected.
const held = {
  exposed: 0,
  affected: 0,
  excessCents: 0,
  corrections: 0,
  outstandingCents: 0,
};
const approved = {
  exposed: full.exposed,
  affected: full.differences,
  excessCents: candidate.rollbackRemaining,
  corrections: candidate.corrections.length,
  outstandingCents: candidate.afterRecovery,
};
export function consequence(decision: Decision) {
  if (!decision) return null;
  return decision === "Approve release" ? approved : held;
}
export function scenario(index: number) {
  if (index === 0) return approved;
  if (index === 2) return held;
  const corrections = candidate.corrections.filter(
    ([, id]) => Number(id) <= warning.exposed,
  );
  return {
    exposed: warning.exposed,
    affected: warning.differences,
    excessCents: warning.delta,
    corrections: corrections.length,
    outstandingCents:
      warning.delta -
      corrections.reduce((sum, [, , amount]) => sum + Number(amount), 0),
  };
}

export function credits(result: typeof trace.candidate) {
  return result.postings.reduce((sum, amount) => sum + amount, 0);
}
export const requests = trace.requests.map(usd).join(" and ");
export const count = (n: number) => n.toLocaleString("en-US");
export function impact(summary: typeof approved) {
  return (
    count(summary.exposed) +
    " orders exposed · " +
    summary.affected +
    " affected · " +
    usd(summary.excessCents) +
    " excess credit · " +
    summary.corrections +
    " correction " +
    (summary.corrections === 1 ? "entry" : "entries") +
    " · " +
    usd(summary.outstandingCents) +
    " outstanding after recovery."
  );
}
