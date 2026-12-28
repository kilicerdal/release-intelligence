import history from "../../evaluation/v10/history/report.json";
import probes from "../../evaluation/v8.0/probes.json";
import { candidate, trace } from "../incident/model";
import { valid, type Row } from "./replay";
import { leaders, portal, verifyTrials, type Report } from "./trial-report";

export const limit = 32 * 1024;
const choices = [
  probes[0],
  probes[1],
  probes[2],
  probes.find((p) => p.probe === "conservation")!,
];
const branches = history.merge.branches.slice(1, 4);

export type Selection = { combined: boolean; total: boolean; wave: number };
export type Stored = {
  kind: "decision";
  selection: Selection | null;
  wave: number;
  checksum: string | null;
};
export type StoredTrials = {
  kind: "database";
  report: Report;
  focus: { portalRequest: number; firstWriter: string } | null;
  checksum: string | null;
};
export type InvestigationFile = Stored | StoredTrials;

export function selectedChecks(total: boolean) {
  return choices.map(({ probe, label, failed }, i) => {
    const selected = i < 3 || total;
    return {
      probe,
      label,
      selected,
      outcome: !selected ? "OMITTED" : failed ? "FAIL" : "PASS",
    };
  });
}

// Closed schema with ASCII keys and integer cents. Compare the entire object
// after sorting keys, preserving array order and every primitive's type.
function canonical(value: unknown, depth = 0): string {
  if (depth > 16) throw Error("Invalid structure");
  if (Array.isArray(value))
    return "[" + value.map((v) => canonical(v, depth + 1)).join(",") + "]";
  if (value && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    return (
      "{" +
      Object.keys(obj)
        .sort()
        .map((k) => JSON.stringify(k) + ":" + canonical(obj[k], depth + 1))
        .join(",") +
      "}"
    );
  }
  return JSON.stringify(value);
}

async function checksum(value: unknown) {
  const bytes = new TextEncoder().encode(canonical(value));
  const out = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(out), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
}

function evidence(wave: number, rows: Row[]) {
  return {
    format: "ri-guided-review-1",
    requirement: "PAYMENT-482",
    scope:
      "Synthetic. Recorded Git experiment and rollout. Three live local control replays. No deployment authorization.",
    candidateDecision: "BLOCK",
    repair: "THREE CONTROLS MATCHED",
    git: { source: "evaluation/v10/history/report.json", branches },
    assertion: {
      source: "evaluation/v8.4/rollout-metrics.json",
      rule: "Posted credits cannot exceed original principal",
      trace,
      excessCents:
        trace.candidate.postings.reduce((n, v) => n + v, 0) - trace.original,
    },
    exposure: {
      source: "evaluation/v8.0/rollout.json",
      checkpoint: candidate.waves[wave],
    },
    live: { source: "assurance/field/lab.py", cases: rows },
  };
}

export async function buildReview(
  { combined, total, wave }: Selection,
  rows: Row[],
) {
  const body = {
    ...evidence(wave, rows),
    format: "ri-guided-review-2",
    review: {
      comparison: combined ? "SAME_ORDER" : "SEPARATE_ORDERS",
      exposurePercent: candidate.waves[wave].percent,
      source: "evaluation/v8.0/probes.json",
      checks: selectedChecks(total),
      outcome: total ? "FAIL" : "INCOMPLETE",
      replayEngine: "PYTHON_ORDERED_CREDITS",
    },
  };
  return { ...body, checksum: await checksum(body) };
}

export async function buildTrialReport(
  report: Report,
  example: number,
  lead: number,
) {
  if (!verifyTrials(report) || !portal[example] || !leaders[lead])
    throw Error("Invalid trial selection");
  const data = {
    ...report,
    format: "ri-refund-race-2",
    focus: { portalRequest: portal[example], firstWriter: leaders[lead] },
  };
  return { ...data, checksum: await checksum(data) };
}

async function readTrials(
  body: Report & Partial<StoredTrials>,
): Promise<StoredTrials> {
  if (body.format === "ri-refund-race-1") {
    if (!verifyTrials(body)) throw Error("Trial evidence mismatch");
    return { kind: "database", report: body, focus: null, checksum: null };
  }
  const report = {
    format: "ri-refund-race-1",
    sessions: body.sessions,
    isolation: body.isolation,
    limit: body.limit,
    trials: body.trials,
  };
  const focus = body.focus;
  if (!focus) throw Error("Missing trial selection");
  const expected = await buildTrialReport(
    report,
    portal.indexOf(focus.portalRequest),
    leaders.indexOf(focus.firstWriter),
  );
  if (canonical(body) !== canonical(expected))
    throw Error("Inconsistent trial report");
  return { kind: "database", report, focus, checksum: expected.checksum };
}

function parse(raw: string) {
  const body = JSON.parse(raw);
  const normalized = canonical(body);
  // JSON.parse keeps the last of duplicate names. A valid parse with fewer
  // member tokens than the input lost at least one name, including escapes.
  const keys = (text: string) => text.match(/"(?:[^"\\]|\\.)*"\s*:/g)?.length;
  const bare = raw.replace(/"(?:[^"\\]|\\.)*"/g, "");
  // Only the trial balance may be negative. Reject exponent/decimal notation
  // and negative zero before JSON's numeric coercion can erase differences.
  if (keys(raw) !== keys(normalized) || /[.+]|-0|\d[eE]/.test(bare))
    throw Error("Invalid JSON members");
  return body;
}

export async function readReview(file: File): Promise<InvestigationFile> {
  if (!file.size || file.size > limit) throw Error("Invalid length");
  const body = parse(
    new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
      await file.arrayBuffer(),
    ),
  );
  if (body.format === "ri-refund-race-1" || body.format === "ri-refund-race-2")
    return readTrials(body);
  const wave = candidate.waves.findIndex(
    (w) => w.percent === body.exposure?.checkpoint?.percent,
  );
  const rows = body.live?.cases;
  if (
    wave < 0 ||
    !Array.isArray(rows) ||
    rows.length !== 3 ||
    !(await Promise.all(rows.map((r, i) => valid(r, i)))).every(Boolean)
  )
    throw Error("Replay mismatch");
  if (body.format === "ri-guided-review-1") {
    if (canonical(body) !== canonical(evidence(wave, rows)))
      throw Error("Inconsistent older review");
    return { kind: "decision", selection: null, wave, checksum: null };
  }
  const selection = {
    wave,
    combined: body.review?.comparison === "SAME_ORDER",
    total: body.review?.checks?.[3]?.selected === true,
  };
  const expected = await buildReview(selection, rows);
  if (canonical(body) !== canonical(expected))
    throw Error("Inconsistent review");
  return { kind: "decision", selection, wave, checksum: expected.checksum };
}
