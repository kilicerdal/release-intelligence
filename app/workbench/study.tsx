"use client";
import { useState } from "react";
import { Download } from "lucide-react";
import retrospective from "../../evaluation/v2/retrospective.json";
import protocol from "../../evaluation/v2/protocol.json";
import predictions from "../../evaluation/v2/predictions.json";
import oracle from "../../evaluation/v2/oracle.json";
import metrics from "../../evaluation/v2/metrics.json";
const methods = {
  ranked: "Change-aware rules",
  fallback: "Qwen + rules fallback",
  ai: "Qwen alone",
  random: "Seeded random",
  priority: "Fixed priority",
  fixed: "Timeout only",
};
function download() {
  const url = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          { protocol, predictions, oracle, metrics, retrospective },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    ),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "selection-study.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function Analysis() {
  const [filter, select] = useState("All");
  return (
    <>
      <div className="labHero">
        <div>
          <small>Local evaluation · One additional test</small>
          <h2>Did AI find more defects?</h2>
          <p>
            Zero additional discoveries with model fallback. Rules remain the
            default.
          </p>
        </div>
        <button onClick={download}>
          <Download />
          Download study
        </button>
      </div>
      <div className="studyGrid">
        <section className="labBox">
          <h3>First test discoveries</h3>
          <p>
            {metrics.trials} synthetic changes · {metrics.defective} defective ·{" "}
            {metrics.detectable} detectable with the available tests.
          </p>
          {Object.entries(methods).map(([key, name]) => {
            const n = metrics.discoveries[key as keyof typeof methods];
            return (
              <div key={key} className="meterLab">
                <span>{name}</span>
                <div>
                  <i style={{ width: (100 * n) / metrics.defective + "%" }} />
                </div>
                <b>
                  {n}/{metrics.defective}
                </b>
              </div>
            );
          })}
          <p>
            All methods had the same catalog and one slot. The scenarios were
            authored for this project. An independent evaluation remains open.
          </p>
        </section>
        <section className="labBox">
          <h3>{protocol.model}</h3>
          {Object.entries(metrics.outputs).map(([k, n]) => (
            <div key={k} className="statLine">
              {k}
              <b>{n}</b>
            </div>
          ))}
          <p>
            Median request · {Math.round(metrics.median_ms)} ms · $0 API fees
          </p>
          <p>
            Fallback vs rules · {metrics.fallback_wins} wins,{" "}
            {metrics.fallback_losses} losses, {metrics.ties} ties
          </p>
          <details>
            <summary>Model and validation</summary>
            <code>{protocol.digest}</code>
            <p>
              Accepted selections must name an available test and cite a
              matching term on a line from this revision. Matching a term does
              not prove that the test will fail.
            </p>
          </details>
        </section>
      </div>
      <section className="labBox mb-5">
        <h3>What changed since the original benchmark?</h3>
        <p>
          Replaying the {retrospective.cases} known green gaps, the original
          rules exposed {retrospective.original} defects. Reordering the same
          catalog exposed {retrospective.ranking_only}. Adding the exact-balance
          test raised that to {retrospective.ranking_and_expanded_catalog}.
          These cases guided development. They measure regression behavior only.
        </p>
        <a href="/evaluation">Open the original evaluation</a>
      </section>
      <section className="labBox">
        <div className="labHead">
          <h3>Inspect each choice</h3>
          <select
            aria-label="Model outcome"
            value={filter}
            onChange={(e) => select(e.target.value)}
          >
            {["All", "Rules missed", "Rejected", "Accepted", "Abstained"].map(
              (f) => (
                <option key={f}>{f}</option>
              ),
            )}
          </select>
        </div>
        {predictions.map((r) => {
          const labels: string[] = (oracle as Record<string, string[]>)[
            String(r.id)
          ];
          const miss = labels.length > 0 && !labels.includes(r.ranked ?? "");
          if (
            filter !== "All" &&
            (filter === "Rules missed" ? !miss : filter !== r.state)
          )
            return null;
          return (
            <details key={r.id} className="pathLab">
              <summary>
                Case {r.id} · {r.state} {miss ? "· Rules missed" : ""}
                <code>{r.lines.join("   /   ")}</code>
              </summary>
              <p>
                Rules · {r.ranked ?? "None"}　 Qwen ·{" "}
                {r.ai ?? "No validated suggestion"}　 Fallback ·{" "}
                {r.fallback ?? "None"}
              </p>
              <p>
                Revealing tests · {labels.join(", ") || "None"}　 Available ·{" "}
                {r.available.join(", ") || "None"}
              </p>
              <p>
                Revision {r.revision} · {r.ms} ms
              </p>
              {r.log && <p>Fixture log · {r.log}</p>}
              <code>Raw output · {r.raw}</code>
            </details>
          );
        })}
      </section>
    </>
  );
}
