"use client";

import { useSyncExternalStore } from "react";
import {
  ArrowLeft,
  ArrowUpRight,
  ArrowDownToLine,
  Search,
  Database,
  Files,
  CalendarDays,
  Coins,
  GitMerge,
} from "lucide-react";
import { usePageTitle, useRunQuery } from "../release";
import { css, report } from "./shared";
import { Incident } from "./incident";
import { Durability, Reconcile, Calendar, Currency } from "./controls";
import { Rollout } from "./rollout";

const pages = [
  { key: "incident", label: "Incident", icon: Search, component: Incident },
  {
    key: "durability",
    label: "PostgreSQL",
    icon: Database,
    component: Durability,
  },
  {
    key: "reconcile",
    label: "Reconciliation",
    icon: Files,
    component: Reconcile,
  },
  {
    key: "calendar",
    label: "Cutoffs",
    icon: CalendarDays,
    component: Calendar,
  },
  { key: "currency", label: "Currencies", icon: Coins, component: Currency },
  { key: "rollout", label: "Rollout", icon: GitMerge, component: Rollout },
];

function subscribe(listener: () => void) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

function download() {
  const blob = new Blob([JSON.stringify(report, null, 2) + "\n"], {
    type: "application/json",
  });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "northstar-ledger.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function Ledger() {
  const hash = useSyncExternalStore(
    subscribe,
    () => location.hash.slice(1),
    () => null,
  );
  const page = pages.find((p) => p.key === hash) ?? pages[0];
  const Content = page.component;
  const query = useRunQuery();
  usePageTitle(hash === null ? "" : page.label + " · Ledger lab");
  return (
    <main data-ledger={page.key} className={css.lab}>
      <div className={css.mast}>
        <div>
          <small>Northstar Bank / Synthetic case</small>
          <h1>Ledger lab</h1>
        </div>
        <button className={css.outline} onClick={download}>
          <ArrowDownToLine aria-hidden />
          Download JSON
        </button>
      </div>
      <div role="navigation" aria-label="Ledger lab" className={css.links}>
        {pages.map(({ key, label, icon: Icon }) => (
          <a
            key={key}
            href={"#" + key}
            aria-current={page.key === key ? "page" : undefined}
          >
            <Icon aria-hidden />
            {label}
          </a>
        ))}
      </div>
      <div id={page.key} className={css.view}>
        <Content />
      </div>
      <div className={css.foot}>
        <a href={"/lab" + query}>
          <ArrowLeft aria-hidden />
          Payment evidence
        </a>
        <span>
          Local replay · Synthetic data · Input hash{" "}
          {report.sourceSha256.slice(0, 10)}
        </span>
        <a href={"/engineering" + query}>
          Engineering lab <ArrowUpRight aria-hidden />
        </a>
      </div>
    </main>
  );
}
