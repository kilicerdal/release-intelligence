"use client";

import { useEffect, useSyncExternalStore } from "react";
import {
  ArrowUpRight,
  ChartNoAxesColumn,
  GitCompareArrows,
  History,
  Microscope,
} from "lucide-react";
import { Top, usePageTitle, useReport } from "../release";
import { Compare } from "./compare";
import { Budget, Reliability } from "./results";
import { Batch, Report, url } from "./record";
import "./arena.css";

function listen(callback: () => void) {
  window.addEventListener("hashchange", callback);
  return () => window.removeEventListener("hashchange", callback);
}
const views = [
  { id: "compare", label: "Compare picks", icon: GitCompareArrows },
  { id: "budget", label: "Regression budget", icon: ChartNoAxesColumn },
  { id: "history", label: "Reliability history", icon: History },
];

export default function Arena() {
  const { data, error, reload } = useReport<Report>("arena");
  const hash = useSyncExternalStore(
    listen,
    () => location.hash.slice(1),
    () => "",
  );
  const [view, version, num] = hash.split("/");
  const current = views.find((v) => v.id === view) ?? views[0];
  useEffect(() => {
    if (window.scrollY > 240) {
      document
        .querySelector<HTMLElement>(".arena h1")
        ?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }, [current.id]);
  const batch: Batch = version === "4.2-A" ? "4.2-A" : "v4";
  const cases = data?.batches[batch];
  const row =
    cases?.find((c) => c.id === Number(num)) ?? cases?.[batch === "v4" ? 7 : 0];
  usePageTitle(current.label + " · AI evaluation arena");

  return (
    <>
      <Top queue />
      <main className="arena">
        <div className="arena-head">
          <div>
            <div className="arena-kicker">
              <Microscope aria-hidden /> Synthetic payments · Recorded locally
            </div>
            <h1 tabIndex={-1}>AI evaluation arena</h1>
            <p>
              Compare first-test choices against observed failures. Every method
              gets one pick.
            </p>
          </div>
          <div className="arena-links">
            <a href="/lab">
              Evidence lab <ArrowUpRight aria-hidden />
            </a>
          </div>
        </div>
        <nav aria-label="Arena views">
          {views.map(({ id, label, icon: Icon }) => (
            <a
              key={id}
              href={id === "compare" ? url("v4", 8) : "#" + id}
              aria-current={current.id === id ? "page" : undefined}
            >
              <Icon aria-hidden />
              {label}
            </a>
          ))}
        </nav>
        {error ? (
          <div role="alert" className="arena-card">
            <p>{error}</p>
            <button onClick={reload}>Try again</button>
          </div>
        ) : !data || !row ? (
          <p role="status">Verifying the recorded studies…</p>
        ) : current.id === "budget" ? (
          <Budget data={data} />
        ) : current.id === "history" ? (
          <Reliability data={data} />
        ) : (
          <Compare data={data} batch={batch} row={row} />
        )}
      </main>
    </>
  );
}
