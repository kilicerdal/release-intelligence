"use client";

import { useSyncExternalStore } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  Download,
  FlaskConical,
  ChartNoAxesColumn,
  FileCheck2,
} from "lucide-react";
import { usePageTitle, useRunQuery } from "../release";
import data from "../../evaluation/benchmarks/report.json";
import { Mutations, Java } from "./Mutations";
import { Scale } from "./Scale";

const tabs = [
  { key: "mutations", label: "Payment mutations", icon: FlaskConical },
  { key: "java", label: "Java PIT", icon: FileCheck2 },
  { key: "scale", label: "Queue scaling", icon: ChartNoAxesColumn },
];

function saveData() {
  const link = document.createElement("a");
  const blob = new Blob([JSON.stringify(data, null, 2) + "\n"], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  link.href = url;
  link.download = "release-benchmarks.json";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
function subscribe(notify: () => void) {
  window.addEventListener("hashchange", notify);
  return () => window.removeEventListener("hashchange", notify);
}

export function Benchmarks() {
  const query = useRunQuery();
  const hash = useSyncExternalStore(
    subscribe,
    () => location.hash,
    () => null,
  );
  const active = tabs.find((t) => hash === "#" + t.key) ?? tabs[0];
  usePageTitle(hash === null ? "" : active.label + " · Benchmark lab");
  return (
    <main className="bm">
      <div className="bm-title">
        <div>
          <small>Recorded locally · Synthetic data</small>
          <h1>Benchmark lab</h1>
        </div>
        <button onClick={saveData}>
          <Download aria-hidden /> Download JSON
        </button>
      </div>
      <div className="bm-tabs" role="navigation" aria-label="Benchmarks">
        {tabs.map(({ key, label, icon: Icon }) => (
          <a
            href={"#" + key}
            key={key}
            aria-current={
              hash !== null && key === active.key ? "page" : undefined
            }
          >
            <Icon aria-hidden />
            {label}
          </a>
        ))}
      </div>
      <div hidden={active.key !== "mutations"}>
        <Mutations />
      </div>
      <div hidden={active.key !== "java"}>
        <Java />
      </div>
      <div hidden={active.key !== "scale"}>
        <Scale />
      </div>
      <div className="bm-footer">
        <a href={"/studio" + query}>
          <ArrowLeft aria-hidden /> Interactive tour
        </a>
        <span>Local run · {data.recorded.slice(0, 10)} UTC</span>
        <a href={"/engineering" + query + "#performance"}>
          Reservation timing <ArrowUpRight aria-hidden />
        </a>
      </div>
    </main>
  );
}
