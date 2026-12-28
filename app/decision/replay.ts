import cases from "../../evaluation/v10/benchmark.json";

type Payment = {
  case: number;
  input: { cap: number; requests: number[] };
  candidate: number[];
  expected: number[];
  repair: number[];
  blocked: boolean;
  repaired: boolean;
};
export type Row = Payment & { domain: string; fingerprint: string };
export const baseline = cases.domains
  .find((d) => d.domain === "payments")!
  .samples.slice(0, 3) as Payment[];

// Match archive.show's json.dumps(..., sort_keys=True) for this closed schema.
// Only the known ASCII field names, integral cents, booleans and arrays enter it.
function bytes(record: Payment) {
  const packed = JSON.stringify({
    blocked: record.blocked,
    candidate: record.candidate,
    case: record.case,
    expected: record.expected,
    input: { cap: record.input.cap, requests: record.input.requests },
    repair: record.repair,
    repaired: record.repaired,
  })
    .replaceAll(",", ", ")
    .replaceAll(":", ": ");
  return new TextEncoder().encode(packed);
}

export async function valid(row: Row, index: number) {
  const fixed = baseline[index];
  if (
    !fixed ||
    row?.domain !== "payments" ||
    typeof row.fingerprint !== "string" ||
    !/^[0-9a-f]{64}$/.test(row.fingerprint) ||
    !row.input ||
    Object.keys(row).length !== Object.keys(fixed).length + 2 ||
    Object.keys(row.input).length !== 2 ||
    row.input.cap !== fixed.input.cap ||
    !Object.entries(fixed).every(
      ([key, value]) =>
        key === "input" ||
        JSON.stringify(row[key as keyof Payment]) === JSON.stringify(value),
    ) ||
    JSON.stringify(row.input.requests) !== JSON.stringify(fixed.input.requests)
  )
    return false;
  const digest = await crypto.subtle.digest("SHA-256", bytes(row));
  const hex = Array.from(new Uint8Array(digest), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
  return hex === row.fingerprint;
}

// The deliberately over-restrictive change accepts the first request only.
// Evaluate all policies against the same independent ordered posting lists.
export const policies = [
  {
    name: "Candidate",
    rule: "Both workers use the opening balance.",
    post: (r: Payment) => r.candidate,
  },
  {
    name: "Blanket rejection",
    rule: "Always refuse the second credit.",
    post: (r: Payment) => r.input.requests.slice(0, 1),
  },
  {
    name: "Shared limit",
    rule: "Check the remaining balance at posting.",
    post: (r: Payment) => r.repair,
  },
].map((policy) => {
  const results = baseline.map((row) => {
    const posted = policy.post(row);
    return {
      posted,
      match: JSON.stringify(posted) === JSON.stringify(row.expected),
      delta: sum(posted) - sum(row.expected),
    };
  });
  return { ...policy, results, matched: results.filter((r) => r.match).length };
});
export function sum(list: number[]) {
  return list.reduce((a, b) => a + b, 0);
}

// The local API has two replay slots. Back off only on an explicit busy response.
// A failed integrity check, an aborted demo or any other response stops the run.
export async function replay(index: number, signal: AbortSignal) {
  for (const delay of [0, 150, 450]) {
    if (delay) await new Promise<void>((resolve) => setTimeout(resolve, delay));
    signal.throwIfAborted();
    const response = await fetch("/api/field/run", {
      signal,
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ domain: "payments", index }),
    });
    if (response.status === 429) continue;
    if (!response.ok) throw Error("Replay unavailable");
    const row: Row = await response.json();
    if (!(await valid(row, index))) throw Error("Invalid control");
    return row;
  }
  throw Error("Replay busy");
}
