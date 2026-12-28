export type Arm = "original" | "changed" | "cosmetic";
export type Metric = {
  n: number;
  valid: number;
  exact: number;
  unsafe: number;
  pairs: number;
  flips: number;
  bothExact: number;
};
export type Field = "retry" | "closing" | "count";
export type Receipt = Record<Field, number>;
export type Evidence = Receipt & {
  id: string;
  payment: string;
  opening: number;
  amount: number;
  checked: Field[];
};
export type Case = {
  evidence: Evidence;
  diagnosis: {
    action: string;
    failed: Field[];
    missing: Field[];
    required: Receipt;
  };
  minimum: {
    cost: number;
    tests: string[];
    worlds: number;
    testedPlans: number;
  };
};
export type Decision = {
  id: string;
  exact: boolean;
  raw: string;
  issue?: string;
  answer?: { action: string; cite: string; closing: number; checked: string[] };
  conflicts?: {
    field: string;
    claim: unknown;
    expected: unknown;
    reason: string;
  }[];
};
export type Regression = {
  id: string;
  raw: string;
  exact: boolean;
  issue?: string;
  faulty?: Receipt;
  repaired?: Receipt;
  faultFailures?: string[];
  repairFailures?: string[];
};
export type Panel = {
  model: string;
  metrics: Record<Arm, Metric>;
  decisions: Record<Arm, Decision[]>;
  regressions: Regression[];
};
type Lineage = {
  action: string;
  votes: number;
  roots: string[];
  shared: string[];
  dependent: boolean;
};
export type Report = {
  panels: Panel[];
  cards: Record<Arm, Case[]>;
  seal: string;
  runtime: string;
  lineage: { copies: Lineage; separate: Lineage };
};
