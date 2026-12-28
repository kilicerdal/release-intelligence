import { useState, type ReactNode } from "react";
import {
  ArrowDownToLine,
  Check,
  Copy,
  ArrowRight,
  CircleAlert,
} from "lucide-react";
import { request, usd } from "../release";
import type { StudyAudit } from "./study-audit";

export type State = {
  balance: number;
  debits: number;
  identity: boolean;
  state: string;
  statuses: number[];
};
export type Reading = {
  actual: State;
  expected: State;
  failed: string[];
  missing: string[];
  outcome: string;
};
export type Input = {
  opening?: number;
  amount: number;
  timeouts: boolean[];
  checks?: string[];
};
export type Proof = {
  case: number;
  input: Input;
  runs: Reading[];
  reproduced: boolean;
  artifact: string;
  drafts?: Record<string, string>;
};
export type Diagnostic = {
  decision: string;
  request: string;
  missing: boolean;
  reason: string;
  diagnostics: Reading[];
  reads: { artifact: string; value: unknown }[];
};
export type Traffic = {
  events: (Reading & {
    version: string;
    scenario: string;
    latency_ms: number;
    trace: string;
    revision: string;
    unconfirmed: boolean;
    receipt: number;
  })[];
  missed: string[];
  action: string;
  prediction: string;
};
export type Method = {
  name: string;
  discoveries: number;
  wins: number;
  losses: number;
  calls: number;
  responses: Record<string, number>;
  median_ms: number | null;
  p95_ms: number | null;
  first_ms: number | null;
  subsequent_median_ms: number | null;
  unnecessary_safe_requests: number;
  complete_safe: number;
  missed_picks: number;
};
export type Study = {
  cases: number;
  defects: number;
  detectable: number;
  incomplete: number;
  methods: Method[];
  untested: string[];
  by_case: {
    case: number;
    family: string;
    state: string;
    failures: Record<string, string[]>;
    detectable: boolean;
  }[];
};
type Snapshot = {
  state: string;
  balance: number;
  debits: number;
  events: number;
};
type Metric = {
  requests: number;
  p95_ms: number;
  p99_ms: number;
  queue_p95_ms: number;
  throughput: number;
  violations: number;
  error_rate: number;
  workers: number;
  passed: boolean;
};
type Drill = {
  crash: {
    at_commit: Snapshot;
    after_restart: Snapshot;
    after_retry: Snapshot;
    recovery_ms: number;
    exit: number;
  };
  events: {
    timeline: {
      tick_ms: number;
      kind: string;
      applied: boolean;
      state: string;
      event: number;
    }[];
    seed: number;
    naive_final: string;
    correct_final: string;
  };
  migration: {
    snapshot: { digest: string };
    recovered: { digest: string };
    backfill_updates: number[];
    restore_ms: number;
    point: string;
  };
  load: Record<string, Metric>;
};
export type Archive = {
  audit: StudyAudit;
  supplement: Record<string, string>;
  bands: {
    bands: Record<
      string,
      {
        median: number;
        review_above_ms: number;
        validation_ms: number;
        review: boolean;
      }
    >;
  };
  study: Study;
  drill: Drill;
  pit: { status: string; line: string; test: string; change: string }[];
  properties: {
    seed: number;
    results: {
      mutant: string;
      input: Input;
      status: string;
      killed_by: string[];
    }[];
  };
  observations: {
    examples: { case: number; study: Diagnostic; evidence: Proof }[];
    comparison: { amount: number; versions: Reading[] }[];
    rollout: Traffic;
  };
  manifest: Record<string, string>;
};

export const labels: Record<string, string> = {
  repeat: "Two lost responses",
  high: "High-value retry",
  exact: "Exact balance",
  timeout: "Lost confirmation",
  normal: "Confirmed debit",
  funds: "Insufficient funds",
  replay: "Completed replay",
  abstain: "Request evidence",
  neither: "Neither choice",
  rules: "Rules",
  fallback: "27B with rules fallback",
  selective: "Selective second opinion",
};
export const cases: Record<number, string> = {
  8: "Repeat submission",
  16: "Two changed policies",
  4: "Limited test inventory",
  5: "Boundary change",
};
export function CasePicker({
  value,
  change,
  disabled = false,
}: {
  value: number;
  change: (n: number) => void;
  disabled?: boolean;
}) {
  return (
    <select
      aria-label="Case"
      disabled={disabled}
      value={value}
      onChange={(e) => change(Number(e.target.value))}
    >
      {[8, 16, 4, 5].map((id) => (
        <option key={id} value={id}>
          Case {id} · {cases[id]}
        </option>
      ))}
    </select>
  );
}
export function useAction() {
  const [error, warn] = useState(""),
    [busy, set] = useState(false);
  async function call<T>(path: string, body: unknown, done: (data: T) => void) {
    if (busy) return;
    warn("");
    set(true);
    try {
      done(await request<T>("lab/" + path, body));
    } catch (e) {
      warn(e instanceof Error ? e.message : "Request failed");
    } finally {
      set(false);
    }
  }
  return {
    call,
    busy,
    error: error ? (
      <div className="rl-warning" role="alert">
        <CircleAlert />
        {error}
      </div>
    ) : null,
  };
}
export function CopyText({
  value,
  caption = "Copy",
}: {
  value: string;
  caption?: string;
}) {
  const [state, set] = useState("");
  return (
    <button
      className="rl-light"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          set("Copied");
        } catch {
          set("Select and copy manually");
        }
        setTimeout(() => set(""), 2200);
      }}
    >
      {state === "Copied" ? <Check /> : <Copy />}
      <span aria-live="polite">{state || caption}</span>
    </button>
  );
}
export function Save({
  data,
  name,
  caption = "Save evidence",
}: {
  data: unknown;
  name: string;
  caption?: string;
}) {
  return (
    <button
      className="rl-light"
      onClick={() => {
        const url = URL.createObjectURL(
          new Blob(
            [typeof data === "string" ? data : JSON.stringify(data, null, 2)],
            { type: "text/plain" },
          ),
        );
        const a = document.createElement("a");
        a.download = name;
        a.href = url;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 3000);
      }}
    >
      <ArrowDownToLine />
      {caption}
    </button>
  );
}
export function Status({ value }: { value: string }) {
  const good = [
    "Pass",
    "settled",
    "Accepted",
    "Killed",
    "KILLED",
    "Verified",
  ].includes(value);
  return (
    <span
      className={
        "rl-tag " +
        (good ? "rl-green" : value === "Failure" ? "rl-red" : "rl-gold")
      }
    >
      {value}
    </span>
  );
}
export function Table({
  titles,
  rows,
}: {
  titles: string[];
  rows: ReactNode[][];
}) {
  return (
    <div
      className="rl-scroll"
      role="region"
      aria-label={titles.join(", ")}
      tabIndex={0}
    >
      <table>
        <thead>
          <tr>
            {titles.map((t) => (
              <th scope="col" key={t}>
                {t}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((cell, j) => (
                <td key={j}>
                  <span className="rl-colLabel" aria-hidden="true">
                    {titles[j]}
                  </span>
                  <span className="rl-cell">{cell}</span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Next({
  href,
  children,
}: {
  href: string;
  children: ReactNode;
}) {
  return (
    <a href={href} className="rl-primary">
      {children}
      <ArrowRight />
    </a>
  );
}
export function Intro({
  over,
  title,
  children,
}: {
  over: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="rl-intro">
      <small>{over}</small>
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}
export function ReadingTable({ result }: { result: Reading }) {
  const show = (v: State, k: keyof State) =>
    k === "balance"
      ? usd(v.balance)
      : k === "statuses"
        ? v.statuses.join(" → ")
        : String(v[k]);
  return (
    <Table
      titles={["Assertion", "Expected", "Observed", "Result"]}
      rows={(
        ["statuses", "balance", "debits", "state", "identity"] as const
      ).map((k) => [
        k,
        show(result.expected, k),
        show(result.actual, k),
        <Status
          key={k}
          value={
            result.missing.includes(k)
              ? "Omitted"
              : result.failed.includes(k)
                ? "Failure"
                : "Pass"
          }
        />,
      ])}
    />
  );
}
