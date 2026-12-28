import rebate from "../../evaluation/v12.11/rebate.json";
import study from "../../evaluation/v13.3/strength.json";

const runs = rebate.runs;
const strength = study.cases["REBATE-7"];
const weak = strength.weak.runs[1];
const proof = runs[3].assertion!;
export const case14 = { weak, strength, proof, runs, rule: rebate.rule };
export const sources = [
  ["Business rule", "REBATE-7 · 10% with half-cent ties rounded up"],
  [
    "Revision pair",
    runs[3].revision.slice(0, 8) + " → " + runs[4].revision.slice(0, 8),
  ],
  ["Required assertion", rebate.test],
  [
    "Failure report",
    "JUnit · expected " + proof.expected + "¢, observed " + proof.actual + "¢",
  ],
  ["Repair report", "JUnit · " + runs[4].passed + " checks passed"],
  [
    "Execution trace",
    "Maven · " + weak.actual + "¢ on the changed calculation",
  ],
  [
    "Independent sweep",
    strength.sweep.observations.toLocaleString("en-US") +
      " purchases · " +
      strength.sweep.candidate +
      " wrong before, " +
      strength.sweep.repair +
      " after",
  ],
  ["Green build", "Maven · " + runs[1].passed + " checks without the tie case"],
] as const;

// Each claim is an OR of sufficient sets. Every item within a set is required.
// A count from the green build is evidence of execution but cannot justify a fix.
export const claims = [
  { name: "The tie case is specified", paths: [[0, 2]] },
  {
    name: "The changed revision underpays",
    paths: [
      [0, 1, 3],
      [0, 1, 5],
    ],
  },
  { name: "The repair passes the required check", paths: [[1, 2, 4]] },
  { name: "The repair clears the tested range", paths: [[0, 1, 6]] },
];
export const allEvidence = (1 << sources.length) - 1;
const bits = (set: number) =>
  sources.map((_, i) => i).filter((i) => set & (1 << i));
const covers = (indices: number[], set: number) =>
  indices.every((i) => set & (1 << i));

export function analyze(set: number) {
  const statuses = claims.map(({ name, paths }) => {
    const repairs = paths
      .map((route) => route.filter((i) => !(set & (1 << i))))
      .sort((a, b) => a.length - b.length);
    return {
      name,
      met: repairs[0].length === 0,
      repairs: repairs.filter((p) => p.length === repairs[0].length),
    };
  });
  const sufficient = (subset: number) =>
    claims.every((claim) => claim.paths.some((route) => covers(route, subset)));
  const complete = statuses.every((s) => s.met);
  const options: number[][] = [];
  let minimum = sources.length + 1;
  for (let change = 0; change <= allEvidence; change++) {
    if (complete ? (change & set) !== change : (change & set) !== 0) continue;
    if (!sufficient(complete ? change : set | change)) continue;
    const items = bits(change);
    if (items.length > minimum) continue;
    if (items.length < minimum) options.length = 0;
    minimum = items.length;
    options.push(items);
  }
  const redundant = complete
    ? bits(set).filter((i) => sufficient(set & ~(1 << i)))
    : [];
  return { statuses, complete, options, minimum, redundant };
}

export function centsFor(units: number) {
  if (!Number.isInteger(units) || units < 1 || units > 500)
    throw Error("Use 1 to 500 units");
  // Equivalent to the two per-unit tariffs in assurance.challenge.design.execute.
  function meter(first: number) {
    let amount = 0;
    for (let i = 1; i <= units; i++)
      amount += i <= first ? 7 : i <= 100 ? 11 : 17;
    return amount;
  }
  const rule =
    Math.min(units, 50) * 7 +
    Math.min(Math.max(units - 50, 0), 50) * 11 +
    Math.max(0, units - 100) * 17;
  return { rule, control: meter(50), fault: meter(51) };
}
export const dollars = (n: number) => "$" + (n / 100).toFixed(2);
export function verdict(before: boolean, after: boolean) {
  return before
    ? after
      ? "Stayed correct"
      : "Introduced an error"
    : after
      ? "Corrected an error"
      : "Stayed incorrect";
}
