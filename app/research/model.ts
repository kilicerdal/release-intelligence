import report from "../../evaluation/research/report.json";

export type Observation = Record<string, string | number | number[] | string[]>;
export type Probe = {
  id: string;
  title: string;
  calls: number;
  steps: { id: string; amount: number; timeout: boolean }[];
  asserts: string[];
  found: string[];
  mismatches: Partial<Record<string, string[]>>;
  expected: Observation;
  observed: Partial<Record<string, Observation>>;
  uniqueChecks: Partial<Record<string, string[]>>;
  additional: Partial<Record<string, string[]>>;
  same: string[];
  exclusive: string[];
};
export type Quarantine = {
  id: string;
  owner: string;
  reason: string;
  created: string;
  expires: string;
};
export const tests: Probe[] = report.suite.tests;
export const faults = report.suite.faults;
export const storageKey = "ri.research.quarantines.1";

export function dateAt(day: string, offset: number) {
  const cursor = new Date(day + "T00:00:00Z");
  if (!Number.isFinite(cursor.valueOf())) return "";
  cursor.setUTCDate(cursor.getUTCDate() + offset);
  return cursor.toISOString().slice(0, 10);
}

export function valid(entry: Quarantine) {
  if (
    !entry ||
    typeof entry !== "object" ||
    Object.keys(entry).length !== 5 ||
    !tests.some((t) => t.id === entry.id)
  )
    return false;
  const text = (value: string, limit: number) =>
    typeof value === "string" &&
    !!value.trim() &&
    value.length <= limit &&
    !/[\p{C}\p{Z}]/u.test(value.replaceAll(" ", ""));
  const date = (value: string) =>
    typeof value === "string" &&
    /^\d{4}-\d\d-\d\d$/.test(value) &&
    dateAt(value, 0) === value;
  return (
    text(entry.owner, 64) &&
    text(entry.reason, 240) &&
    date(entry.created) &&
    date(entry.expires) &&
    entry.expires > entry.created &&
    entry.expires <= dateAt(entry.created, 30)
  );
}

export function loadEntries(text: string | null): Quarantine[] {
  if (!text) return [];
  if (text.length > 16000) throw new Error("Invalid local data");
  const value = JSON.parse(text);
  if (
    !Array.isArray(value) ||
    value.length > tests.length ||
    !value.every(valid) ||
    new Set(value.map((row) => row.id)).size !== value.length
  )
    throw new Error("Invalid local data");
  return value;
}

export function detected(test: Probe, strengthened: boolean) {
  return strengthened
    ? [...test.found, ...(test.additional.ids ?? [])]
    : test.found;
}

type Pick = { selected: string[]; calls: number };
function better(candidate: Pick, current?: Pick) {
  if (!current) return true;
  if (candidate.selected.length !== current.selected.length)
    return candidate.selected.length < current.selected.length;
  if (candidate.calls !== current.calls) return candidate.calls < current.calls;
  return candidate.selected.join() < current.selected.join();
}

export function active(entry: Quarantine, asOf: string) {
  return entry.created <= asOf && asOf < entry.expires;
}

// Keep the cheapest representative for each reachable set of detected faults.
export function optimize(
  entries: Quarantine[],
  asOf: string,
  strengthened: boolean,
) {
  const excluded = entries
    .filter((entry) => active(entry, asOf))
    .map((entry) => entry.id);
  const choices = new Map<number, Pick>([[0, { selected: [], calls: 0 }]]);
  let all = 0;
  for (const test of tests) {
    if (excluded.includes(test.id)) continue;
    const found = detected(test, strengthened);
    const hits = faults.reduce(
      (bits, f, index) => (found.includes(f.id) ? bits | (1 << index) : bits),
      0,
    );
    all |= hits;
    for (const [mask, prior] of Array.from(choices.entries())) {
      const key = mask | hits;
      const next = {
        selected: [...prior.selected, test.id],
        calls: prior.calls + test.calls,
      };
      if (better(next, choices.get(key))) choices.set(key, next);
    }
  }
  const plan = {
    ...choices.get(all)!,
    detected: faults.filter((_, i) => all & (1 << i)).map((f) => f.id),
    survivors: faults.filter((_, i) => !(all & (1 << i))).map((f) => f.id),
  };
  const baseline = strengthened
    ? report.suite.strengthened
    : report.suite.baseline;
  const lost = baseline.detected.filter((id) => !plan.detected.includes(id));
  return { plan, lost, excluded };
}
export type Scenario = ReturnType<typeof optimize>;

export function download(name: string, value: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
}
