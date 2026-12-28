"use client";

import { useSyncExternalStore, useEffect } from "react";
import {
  Activity,
  ArrowLeft,
  ArrowUpRight,
  ArrowLeftRight,
  ChartSpline,
  Download,
  FileJson,
  GitCompareArrows,
  Layers3,
} from "lucide-react";
import { usePageTitle, useRunQuery } from "../release";
import { history, url, download, choose, type Revision } from "./data";
import { Timeline, Compare, Contract } from "./Revisions";
import { Stability, Failures } from "./Diagnostics";
import { Independent } from "./Independent";

const sections = [
  {
    id: "timeline",
    label: "Risk timeline",
    icon: ChartSpline,
    component: Timeline,
  },
  {
    id: "compare",
    label: "Compare",
    icon: GitCompareArrows,
    component: Compare,
  },
  {
    id: "contract",
    label: "API contract",
    icon: FileJson,
    component: Contract,
  },
  { id: "stability", label: "Reruns", icon: Activity, component: Stability },
  { id: "failures", label: "Failures", icon: Layers3, component: Failures },
];
function subscribe(fn: () => void) {
  window.addEventListener("hashchange", fn);
  return () => window.removeEventListener("hashchange", fn);
}
function Selector({
  name,
  value,
  update,
}: {
  name: string;
  value: Revision;
  update: (v: Revision) => void;
}) {
  return (
    <label>
      {name}
      <select
        value={value.id}
        onChange={(e) => update(history.find((x) => x.id === e.target.value)!)}
      >
        {history.map((x) => (
          <option key={x.id} value={x.id}>
            {x.id} · {x.title}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Signals() {
  const hash = useSyncExternalStore(
    subscribe,
    () => location.hash,
    () => null,
  );
  const { view, base, target } = choose(hash);
  const pair = { base, target };
  const selected = sections.find((v) => v.id === view) ?? sections[0];
  const View = selected.component;
  const query = useRunQuery();
  usePageTitle(hash === null ? "" : selected.label + " · Release signals");
  useEffect(() => {
    if (window.scrollY > 220) {
      document
        .querySelector<HTMLElement>(".sig h1")
        ?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }, [selected.id]);
  return (
    <main className="sig">
      <div className="sig-head">
        <div>
          <small>Northstar / Synthetic history</small>
          <h1 tabIndex={-1}>Release signals</h1>
        </div>
        <button className="sig-light" onClick={download}>
          <Download aria-hidden />
          Download JSON
        </button>
      </div>
      <nav aria-label="Release signals">
        {sections.map(({ id, label, icon: Icon }) => (
          <a
            key={id}
            href={url(id, pair)}
            aria-current={
              hash !== null && id === selected.id ? "page" : undefined
            }
          >
            <Icon aria-hidden />
            {label}
          </a>
        ))}
      </nav>
      <div className="sig-pair">
        <Selector
          name="Compare from"
          value={base}
          update={(value) =>
            (location.hash = url(selected.id, {
              base: value,
              target: value === target ? base : target,
            }))
          }
        />
        <a
          className="sig-light"
          title="Swap revisions"
          aria-label="Swap revisions"
          href={url(selected.id, { base: target, target: base })}
        >
          <ArrowLeftRight aria-hidden />
        </a>
        <Selector
          name="Inspect revision"
          value={target}
          update={(value) =>
            (location.hash = url(selected.id, {
              base: value === base ? target : base,
              target: value,
            }))
          }
        />
        <div className="sig-meta" role="status">
          {base.id} → {target.id} · {target.tests.length} tests ×{" "}
          {target.tests[0].runs.length} attempts
        </div>
      </div>
      <View key={base.id + target.id} {...pair} />
      {selected.id === "contract" && <Independent />}
      <div className="sig-foot">
        <a href={"/studio" + query + "#simulator"}>
          <ArrowLeft />
          Simulate a payment
        </a>
        <span>Six synthetic commits · Local replay · Advisory only</span>
        <a href={"/arena" + query + "#budget"}>
          Regression budget <ArrowUpRight />
        </a>
      </div>
    </main>
  );
}
