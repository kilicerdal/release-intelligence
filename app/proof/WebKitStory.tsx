"use client";

import { useState } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import replay from "../../evaluation/launch/webkit.json";
import failure from "../../evaluation/launch/initial-timeouts.json";
import { Outside } from "./Center";

const repo = "https://github.com/kilicerdal/release-intelligence";
const steps = ["HTML arrives", "Scripts attach", "Action works"];
export function WebKitStory({ offline = false }: { offline?: boolean }) {
  const [step, advance] = useState(0);
  const [page, choose] = useState("reviews");
  const [engine, change] = useState("webkit");
  const queue = page === "reviews";
  return (
    <main
      aria-labelledby="replay-heading"
      className="pc"
      data-exercise="regression-story"
      tabIndex={-1}
    >
      <div className="pc-top">
        <a href={offline ? "#engineering" : "/proof"}>
          <ArrowLeft size={16} />
          Engineering evidence
        </a>
        <Outside url={repo + "/commit/" + replay[1].revision}>
          Inspect the fix
        </Outside>
      </div>
      <header className="pc-hero">
        <span>Incident review · WebKit</span>
        <h1 id="replay-heading">It looked ready. Was it?</h1>
        <p>
          {failure.counts.failures} timeouts in {failure.counts.tests} browser
          and API checks. The review queue and evidence intake displayed active
          controls before JavaScript could handle input.
        </p>
      </header>
      <section className="pc-sheet">
        <div className="pc-select">
          <label>
            Control
            <select
              value={page}
              onChange={(e) => {
                choose(e.target.value);
                advance(0);
              }}
            >
              <option value="reviews">Queue search</option>
              <option value="intake">Continue to mapping</option>
            </select>
          </label>
          <label>
            Browser
            <select value={engine} onChange={(e) => change(e.target.value)}>
              <option value="webkit">WebKit</option>
              <option value="chromium">Chromium</option>
              <option value="firefox">Firefox</option>
            </select>
          </label>
        </div>
        <div role="group" aria-label="Replay stage" className="pc-group">
          {steps.map((label, i) => (
            <button
              key={label}
              onClick={() => advance(i)}
              aria-pressed={step === i}
            >
              {i + 1} · {label}
            </button>
          ))}
        </div>
        <div className="pc-pair" aria-live="polite">
          {replay.map((entry, i) => {
            const sample = entry.samples.find(
              (s) => s.engine === engine && s.page === page,
            )!;
            const vulnerable = !step && sample.enabledBeforeScripts;
            return (
              <article
                key={entry.revision}
                className={vulnerable ? "pc-risk" : ""}
              >
                <div className="pc-eyebrow">
                  {i ? "After" : "Before"} · {entry.revision.slice(0, 7)}
                </div>
                <h2>
                  {vulnerable
                    ? "Enabled too early"
                    : !step
                      ? "Input disabled"
                      : step === 1
                        ? "Ready for input"
                        : sample.afterScripts === "passed"
                          ? "Action confirmed"
                          : "Check failed"}
                </h2>
                <p>
                  {step === 2
                    ? queue
                      ? "The parcel link contains both the new query and a run ID."
                      : "The next step offers Check evidence."
                    : step === 1
                      ? queue
                        ? "Enter “parcel” after the queue loads."
                        : "Choose Continue to mapping after the form loads."
                      : vulnerable
                        ? "A visitor can act while the scripts are held. The page can lose that action."
                        : "The browser prevents the first action until the page restores its state."}
                </p>
                <Outside
                  url={repo + "/actions/runs/" + entry.workflow + "/attempts/1"}
                >
                  {i ? "Passing workflow" : "Original failure"}
                </Outside>
              </article>
            );
          })}
        </div>
        <button
          className="pc-next"
          onClick={() => advance((step + 1) % steps.length)}
        >
          {step === 2 ? "Restart replay" : "Next stage"}
          <ArrowRight size={16} />
        </button>
      </section>
      <section className="pc-sheet">
        <h2>How I checked the timing</h2>
        <p>
          I rebuilt both commits and held their initial scripts in Playwright.
          All three engines exposed both controls early on the original build.
          The repair disabled input until the page restored its state. The
          search results now hide stale links while a new query is pending.
        </p>
        <p>
          These are recorded local observations. The hosted failure named the
          tests and timeouts. It did not record the exact action that timed out,
          so the replay demonstrates a timing defect without proving it caused
          both timeouts.
        </p>
        <code className="pc-hash">
          .venv/bin/python -m scripts.replay_webkit --run
        </code>
        <p>
          Run from a full clone with the local test prerequisites. The saved
          observations can be checked offline without Git history by omitting{" "}
          <code>--run</code>.
        </p>
        <div className="pc-links">
          <a href={offline ? "#payment-focus" : "/regression-story/payment"}>
            Separate investigation · a lost payment edit
            <ArrowRight size={16} aria-hidden="true" />
          </a>
        </div>
      </section>
    </main>
  );
}
