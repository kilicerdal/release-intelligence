"use client";

import release from "../release.json";
import { ArrowLeft } from "lucide-react";
import { Challenge } from "./Challenge";
import { ProofLab } from "./ProofLab";
import { FixTest, Influence, Calibration } from "./ModelLab";
import { Race14 } from "../decision/Race14";
import { Investigation14 } from "../regression/Investigation14";

import { paths14 } from "./paths";
import { observationFor } from "./record15";
import { Evidence } from "./Evidence";
export { paths14 };

export function Review({
  view,
  offline = false,
  query = "",
}: {
  view: string;
  offline?: boolean;
  query?: string;
}) {
  const record = observationFor(view);
  if (record)
    return <Evidence record={record} offline={offline} query={query} />;
  const [mode, title] = paths14.find(([key]) => key === view) ?? paths14[0];
  const nav = (
    <nav aria-label="Workshop" className="rv-nav">
      {paths14.map(([key, title]) => (
        <a
          key={key}
          href={"#" + key}
          aria-current={key === mode ? "page" : undefined}
        >
          {title}
        </a>
      ))}
    </nav>
  );
  return (
    <main
      aria-label={"Release workshop · " + title}
      className="rv14"
      data-exercise={mode}
      tabIndex={-1}
    >
      <div className="rv-title">
        <h1>Release workshop</h1>
        <a href={offline ? "#home" : "/decision" + query}>
          <ArrowLeft aria-hidden="true" />
          {offline ? "Back to cases" : "Release decision"}
        </a>
      </div>
      <div className="rv-desktop">{nav}</div>
      <details className="rv-mobile" key={mode}>
        <summary>Explore · {title}</summary>
        {nav}
      </details>
      {mode === "race" ? (
        <Race14 offline={offline} />
      ) : mode === "parcel" ? (
        <Investigation14 />
      ) : (
        <div className="rv-body">
          {mode === "case-review" ? (
            <Challenge />
          ) : mode === "proof-lab" ? (
            <ProofLab />
          ) : mode === "model-test" ? (
            <FixTest />
          ) : mode === "second-opinion" ? (
            <Influence />
          ) : (
            <Calibration />
          )}
        </div>
      )}
      <p className="rv-end">
        Release Intelligence · {release.tag} · Synthetic cases ·{" "}
        {mode === "race" && !offline
          ? "Run a live check only on request."
          : "Local practice with recorded evidence."}
      </p>
    </main>
  );
}
