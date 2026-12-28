import { useState } from "react";
import { ArrowRight, Download, FileJson, Trash2 } from "lucide-react";
import { practice, save, trial, type Run } from "./record";

export function Practice({
  initial,
  entries,
  store,
}: {
  initial?: string;
  entries: Run[];
  store: (items: Run[]) => void;
}) {
  const [product, select] = useState(
    initial && trial.participants.includes(initial)
      ? initial
      : trial.participants[0],
  );
  const [raw, write] = useState("");
  const [time, watch] = useState("");
  const [charge, cost] = useState("");
  const [error, fail] = useState("");
  const [message, notify] = useState("");
  const used = entries.some((r) => r.name === product);
  function reset() {
    write("");
    watch("");
    cost("");
    fail("");
    notify("");
  }
  function submit() {
    try {
      const item = practice(product, raw, time, charge);
      store([...entries.filter((e) => e.name !== item.name), item]);
      reset();
      notify(
        product +
          " · " +
          item.points +
          "/8 correct. Practice only. The recorded results are unchanged.",
      );
    } catch (e) {
      notify("");
      fail(e instanceof Error ? e.message : "Unable to read the response.");
    }
  }
  return (
    <div className="trial-import">
      <div className="trial-two">
        <section className="trial-card">
          <small>Step 1 · No answer key</small>
          <h2>Share the same packet</h2>
          <p>
            Use the untouched text in a fresh conversation. Keep the first
            reply. The file contains the requirement, six probes, eight changes
            and the response format.
          </p>
          <button
            type="button"
            onClick={() => save(trial.trial + ".txt", trial.packet)}
          >
            <Download />
            Download packet
          </button>
          <details>
            <summary>Preview prompt</summary>
            <pre>{trial.packet}</pre>
          </details>
          <p className="trial-footnote">
            The project makes no provider calls here. Any separate product has
            its own terms and possible charges. The published cases are now
            practice material.
          </p>
        </section>
        <section className="trial-card">
          <small>Step 2 · Local scoring</small>
          <h2>Compare a response</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submit();
            }}
            onChange={() => {
              fail("");
              notify("");
            }}
          >
            <label>
              Product label
              <select
                value={product}
                onChange={(e) => {
                  select(e.target.value);
                  reset();
                }}
              >
                {trial.participants.map((name) => (
                  <option key={name}>{name}</option>
                ))}
              </select>
            </label>
            <label>
              Response JSON
              <textarea
                placeholder="Paste the original JSON object"
                autoComplete="off"
                autoCapitalize="off"
                spellCheck={false}
                value={raw}
                onChange={(e) => write(e.target.value)}
                aria-describedby="trial-bounds"
              />
            </label>
            <p id="trial-bounds">
              Maximum 4 KiB. Omit names, keys and personal information.
              Malformed replies earn 0/8 and stay out of the comparison.
            </p>
            <div className="trial-pair">
              <label>
                Batch time (s)
                <input
                  placeholder="Unknown"
                  inputMode="decimal"
                  value={time}
                  onChange={(e) => watch(e.target.value)}
                />
              </label>
              <label>
                API charge (USD)
                <input
                  placeholder="Unknown"
                  inputMode="decimal"
                  value={charge}
                  onChange={(e) => cost(e.target.value)}
                />
              </label>
            </div>
            <p>
              Both measurements are optional and self-reported. Leave them blank
              if unknown.
            </p>
            <button type="submit">
              <FileJson />
              {used ? "Replace practice result" : "Score practice reply"}
            </button>
            {error && (
              <p className="trial-error" role="alert">
                {error}
              </p>
            )}
            <div role="status">
              {message && <p className="trial-okay">{message}</p>}
            </div>
          </form>
        </section>
      </div>
      <div className="trial-bottom">
        <p>
          {entries.length} practice {entries.length === 1 ? "reply" : "replies"}{" "}
          in memory. Reload to clear. One per product label.
        </p>
        {entries.length > 0 && (
          <button
            onClick={() => {
              store([]);
              reset();
              notify("Practice results cleared.");
            }}
            className="trial-plain"
          >
            <Trash2 />
            Clear practice
          </button>
        )}
        <a href="#scores">
          Review results
          <ArrowRight />
        </a>
      </div>
    </div>
  );
}
