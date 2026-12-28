export type Batch = "v4" | "4.2-A";
export type Grade = {
  method: string;
  state: string;
  selection: string | null;
  line: number | null;
  matches: string[];
  failed_fields: string[] | null;
  credited: boolean;
};
export type Trial = {
  id: number;
  prompt: string;
  revision: string;
  lines: string[];
  available: Record<string, { test: string; requirement: string }>;
  failures: Record<string, string[]>;
  risk: string[] | null;
  grades: Grade[];
};
export type Summary = {
  version: string;
  method: string;
  trials: number;
  faults: number;
  credited: number;
  missed: number;
  accepted: number;
  weak: number;
  unsupported: number;
  abstained: number;
  requests: number | null;
};
type Timing = {
  trials: number;
  detected: number;
  samples_ms: number[];
  median_ms: number;
};
export type Report = {
  batches: Record<Batch, Trial[]>;
  products: string[];
  protocol: {
    fingerprint: string;
    registered: string;
    drawn: string;
    sealed: string;
    scored: string;
    models: Record<string, string>;
  };
  history: Summary[];
  timing: Record<"full" | "risk", Timing>;
};

const names: Record<string, string> = {
  rules: "Ranked rules",
  "qwen2.5-coder:3b": "Qwen 2.5 Coder 3B",
  "qwen3.5:27b": "Qwen 3.5 27B",
};
export function nameOf(method: string) {
  return names[method] ?? method;
}
export function url(batch: Batch, id: number) {
  return "#compare/" + batch + "/" + id;
}
export function differs(row: Trial) {
  const picks = new Set(
    row.grades.map((g) => JSON.stringify([g.selection, g.line, g.state])),
  );
  return picks.size > 1;
}
