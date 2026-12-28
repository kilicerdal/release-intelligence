export type Rule = {
  key: string;
  title: string;
  severity: string;
  paths: string[];
  tests: string[];
};
export type Policy = {
  repo: string;
  workflow: string;
  dependencies: string[];
  requirements: Rule[];
};
export type Packet = {
  policy: Policy;
  changed: string[];
  revision: string;
  report: string;
};
export type Inventory = Record<string, string>;
export type Evidence = Omit<Packet, "report"> & {
  reportDigest: string;
  mapDigest: string;
  tests: Inventory;
  hard: string[];
  risks: string[];
  rows: (Rule & { affected: string[]; states: Inventory; status: string })[];
  github: null | {
    pr: number;
    run: number;
    attempt: number;
    conclusion: string;
    archive: string;
  };
};
export type Entry = {
  role?: string;
  reviewer: string;
  authenticated: boolean;
  subject?: string;
  reason?: string;
  kind: string;
  available?: boolean;
  reference?: string;
  sourcePosition?: number;
  stale?: boolean;
  owner?: string;
  until?: string;
  seal: string;
};
export type Ticket = {
  id: string;
  user: string | null;
  roles: string[];
  evidence: Evidence;
  state: "Waiting" | "Cleared" | "Blocked";
  approvals: Record<string, Entry>;
  upstream: Record<string, Entry>;
  risks: Record<string, Entry>;
  hold?: Entry;
  blocks: string[];
  linkedExpiries: string[];
  position: number;
  latest: number;
  historical: boolean;
  at: string;
  timeline: (Entry & { position: number; at: string })[];
};
export type Busy = (op: () => Promise<void>) => void;
export async function readFile(file: File, max: number) {
  if (file.size > max)
    throw Error(
      "Choose a file under " + max.toLocaleString("en-US") + " bytes.",
    );
  return new TextDecoder("utf-8", { fatal: true }).decode(
    await file.arrayBuffer(),
  );
}
export function download(value: unknown, filename: string) {
  const href = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(href), 10000);
}
