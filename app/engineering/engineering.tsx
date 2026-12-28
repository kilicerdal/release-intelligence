"use client";

import { useSyncExternalStore } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  Download,
  Ticket,
  Activity,
  Gauge,
} from "lucide-react";
import { usePageTitle, useRunQuery } from "../release";
import report from "../../evaluation/engineering/report.json";
import { Theatre } from "./theatre";
import { Faults, Performance } from "./results";

const views = [
  { key: "theatre", label: "Reservations", icon: Ticket },
  { key: "drills", label: "Fault drills", icon: Activity },
  { key: "performance", label: "Performance", icon: Gauge },
];

function saveReport() {
  const file = new Blob([JSON.stringify(report, null, 2) + "\n"], {
    type: "application/json",
  });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = "juniper-engineering.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function subscribe(listener: () => void) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

export function Engineering() {
  const query = useRunQuery();
  const hash = useSyncExternalStore(
    subscribe,
    () => location.hash,
    () => null,
  );
  const tab = views.find((v) => hash === "#" + v.key) ?? views[0];
  usePageTitle(hash === null ? "" : tab.label + " · Engineering lab");
  return (
    <main className="eng">
      <div className="eng-top">
        <div>
          <small>Juniper Theatre / Box office</small>
          <h1>Engineering lab</h1>
        </div>
        <div className="eng-source">
          <span>Recorded locally · Synthetic data</span>
          <button onClick={saveReport}>
            <Download aria-hidden /> Download JSON
          </button>
        </div>
      </div>
      <div
        className="eng-switch"
        role="navigation"
        aria-label="Engineering lab"
      >
        {views.map(({ key, label, icon: Icon }) => (
          <a
            key={key}
            href={"#" + key}
            aria-current={hash !== null && tab.key === key ? "page" : undefined}
          >
            <Icon aria-hidden />
            {label}
          </a>
        ))}
      </div>
      {tab.key === "theatre" ? (
        <Theatre />
      ) : tab.key === "drills" ? (
        <Faults />
      ) : (
        <Performance />
      )}
      <div className="eng-bottom">
        <a href={"/studio" + query}>
          <ArrowLeft aria-hidden /> Return to the tour
        </a>
        <span>
          PostgreSQL {Math.floor(report.postgres / 10000)}.
          {report.postgres % 10000} · {report.recorded.slice(0, 10)} UTC
        </span>
        <a href={"/lab" + query}>
          Payment evidence <ArrowUpRight aria-hidden />
        </a>
      </div>
    </main>
  );
}
