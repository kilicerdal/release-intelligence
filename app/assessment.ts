import type { Artifact } from "./evidence";
export type Row = {
  key: string;
  title: string;
  severity: string;
  rule: string;
  journey: string;
  api: string;
  covered: boolean;
  links: string[];
  level: string;
  component: string;
  impacted: boolean;
  direct: string[];
  failed: string[];
  missing: string[];
  related: string[];
  reason: string;
};
export type Test = {
  assertions?: {
    field: string;
    actual: string | number;
    expected: string | number;
    passed: boolean;
  }[];
  missing?: string[];
  proof?: { origin: string; source: string };
  calls?: {
    route: string;
    status: number;
    target: number;
    timeout: boolean;
    lines: number[];
  }[];
  name: string;
  group: string;
  duration: number;
  status: string;
  raw: string;
  artifacts?: string[];
};
export type Data = {
  project: string;
  projects: string[];
  viewer: { name: string | null; review: boolean };
  provenance?: {
    endpoint: string;
    implementation: string;
    component: string;
    suite_revision: string;
    configuration: string;
    configuration_revision: string;
  };
  policy: string;
  current_run: number;
  assurance?: boolean;
  variant?: string;
  number?: number;
  probe?: boolean;
  telemetry?: { id: string; ms: number };
  custom?: { repo: string; branch: string; title: string; number: number };
  findings: {
    priority: number;
    subject: string;
    detail: string;
    action: string;
    sources: string[];
  }[];
  failures: {
    test: string;
    category: string;
    signal: string;
    confidence: string;
    origin?: string;
  }[];
  map: Row[];
  hits: string[];
  changed?: number[];
  artifacts?: Artifact[];
  issues?: string[];
  github?: {
    repo: string;
    number: number;
    head: string;
    branch: string;
    base: string;
    title: string;
    run: number;
    attempt: number;
    conclusion: string;
  };
  runs: {
    id: number;
    created: string;
    revision: string;
    probe: boolean;
    expired?: string;
  }[];
  archived: boolean;
  id: number;
  revision: string;
  created: string;
  status: string;
  green: boolean;
  valid: boolean;
  file: string;
  diff: string[];
  rows: Row[];
  tests: Test[];
  suggestion?: {
    text: string;
    summary?: string;
    model: string;
    seconds: number;
    choice: { added_line: string; requirement: string };
  };
  history: {
    id: number;
    created: string;
    outcome: string;
    assessment: string;
    reviewer: string;
    rationale: string;
    context?: {
      policy: string;
      override: boolean;
      findings: string[];
      followup: string;
      manifest?: string;
      previous: number;
      verified_user: boolean;
    };
  }[];
};

export type Panel = Row | Test | string;
export const tabs = {
  overview: ["Overview", "Overview"],
  map: ["Impact map", "Map"],
  change: ["Code changes", "Code"],
  tests: ["Test results", "Test"],
  files: ["Evidence", "Evidence"],
  log: ["Decision log", "Log"],
} as const;
export type Tab = keyof typeof tabs;
export function readTab(hash: string): Tab {
  const key = hash.split("/")[0];
  return Object.prototype.hasOwnProperty.call(tabs, key)
    ? (key as Tab)
    : "overview";
}
export function assessmentHash(
  tab: Tab,
  panel: Panel,
  file: string,
  focus: string,
) {
  if (typeof panel === "object" && "key" in panel)
    return "#" + encodeURIComponent(panel.key);
  if (tab === "overview") return "";
  return (
    "#" +
    tab +
    (tab === "files"
      ? "/" + encodeURIComponent(file)
      : tab === "map"
        ? "/" + encodeURIComponent(focus)
        : "")
  );
}
