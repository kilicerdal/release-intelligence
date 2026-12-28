import report from "../../evaluation/signals/report.json";

export const history = report.revisions;
export const diffs = report.comparisons;
export type Revision = (typeof history)[number];
export type Case = Revision["tests"][number];
export type Pair = { base: Revision; target: Revision };
export const url = (view: string, pair: Pair) =>
  "#" + view + "/" + pair.base.id + "/" + pair.target.id;
export const cost = (amount: number) =>
  new Intl.NumberFormat("en-US", { currency: "USD", style: "currency" }).format(
    amount / 100,
  );
export function delta(before: number, after: number) {
  return before === after
    ? "No change"
    : (after > before ? "+" : "−") + Math.abs(after - before);
}
export function choose(raw: string | null) {
  const [view, from, to] = raw?.slice(1).split("/") ?? [];
  const target = history.find((x) => x.id === to) ?? history[3];
  const base =
    history.find((x) => x.id === from && x.id !== target.id) ??
    (target.id === history[2].id ? history[1] : history[2]);
  return { view, base, target };
}
export function download() {
  const link = document.createElement("a");
  const address = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2) + "\n"], {
      type: "application/json",
    }),
  );
  link.href = address;
  link.download = "northstar-release-signals.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(address), 30000);
}
