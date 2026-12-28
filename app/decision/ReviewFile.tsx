import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  Download,
  GitCompareArrows,
  FileCheck2,
  FileUp,
  ShieldCheck,
} from "lucide-react";
import { EvidenceChanges, SavedTrials, type Opened } from "./SavedEvidence";
import { candidate, save, usd } from "../incident/model";
import { baseline, type Row } from "./replay";
import {
  buildReview,
  readReview,
  selectedChecks,
  type Selection,
} from "./review";

export function DownloadReview({
  selection,
  rows,
  onExport,
}: {
  selection: Selection;
  rows: Row[];
  onExport?: () => void;
}) {
  const [contents, set] = useState<string | null>(null);
  const { combined, total, wave } = selection;
  useEffect(() => {
    let current = true;
    buildReview({ combined, total, wave }, rows).then(
      (doc) => {
        if (current) set(JSON.stringify(doc, null, 2) + "\n");
      },
      () => {
        if (current) set("");
      },
    );
    return () => {
      current = false;
    };
  }, [rows, combined, total, wave]);
  if (contents === "")
    return (
      <p role="alert">
        The receipt could not be verified. Run the controls again.
      </p>
    );
  if (contents === null)
    return <span role="status">Checking the decision file…</span>;
  return (
    <button
      onClick={() => {
        save("PAYMENT-482-review.json", contents);
        onExport?.();
      }}
    >
      <Download /> Download decision
    </button>
  );
}

export function ReviewFile({
  restore,
}: {
  restore: (selection: Selection) => void;
}) {
  const [first, setFirst] = useState<Opened | null>(null);
  const [second, setSecond] = useState<Opened | null>(null);
  const [status, setStatus] = useState<
    "initial" | "working" | "invalid" | "incompatible" | "ready"
  >("initial");
  const input = useRef<HTMLInputElement>(null);
  const compare = useRef<HTMLInputElement>(null);
  const generation = useRef(0);
  async function open(file: File, comparing = false) {
    const id = ++generation.current;
    setSecond(null);
    if (!comparing) setFirst(null);
    setStatus("working");
    try {
      const data = await readReview(file);
      if (id !== generation.current) return;
      if (comparing && data.kind !== first?.data.kind) {
        setStatus("incompatible");
        return;
      }
      const update = comparing ? setSecond : setFirst;
      update({ name: file.name, data });
      setStatus("ready");
    } catch {
      if (id === generation.current) setStatus("invalid");
    }
  }
  const stored = first?.data.kind === "decision" ? first.data : null;
  const selection = stored?.selection;
  const checkpoint = stored && candidate.waves[stored.wave];
  return (
    <>
      <section className="sc-lead">
        <div>
          <span className="dc-kicker">PAYMENT-482 · Local file</span>
          <h2>Review saved evidence</h2>
          <p>
            Open a decision from Repair or a report from Database trials. Choose
            a second file of the same type to compare them. Files stay in this
            browser.
          </p>
        </div>
        <input
          hidden
          ref={input}
          type="file"
          aria-label="Saved decision JSON"
          accept=".json,application/json"
          onChange={(e) => {
            const file = e.currentTarget.files?.[0];
            e.currentTarget.value = "";
            if (file) void open(file);
          }}
        />
        <div className="sc-actions">
          <button
            className={first ? "sc-slim" : undefined}
            onClick={() => input.current?.click()}
          >
            <FileUp />
            {first ? "Replace first file" : "Open saved JSON"}
          </button>
          {first && (
            <>
              <input
                hidden
                ref={compare}
                type="file"
                aria-label="Comparison JSON"
                accept=".json,application/json"
                onChange={(e) => {
                  const file = e.currentTarget.files?.[0];
                  e.currentTarget.value = "";
                  if (file) void open(file, true);
                }}
              />
              <button onClick={() => compare.current?.click()}>
                <GitCompareArrows />
                {second ? "Replace second file" : "Compare another file"}
              </button>
              {second && (
                <button className="sc-slim" onClick={() => setSecond(null)}>
                  Close comparison
                </button>
              )}
            </>
          )}
        </div>
      </section>
      {status === "working" && <div role="status">Checking the file…</div>}
      {status === "invalid" && (
        <div role="alert" className="dc-card rr-error">
          <strong>
            {first ? "Second file rejected." : "Decision not restored."}
          </strong>{" "}
          Choose an original PAYMENT-482 JSON export of up to 32 KiB. Its
          evidence and any checksums must match.
        </div>
      )}
      {status === "incompatible" && (
        <div role="alert" className="dc-card rr-error">
          Choose two decisions or two database reports. They document different
          experiments.
        </div>
      )}
      {first && (
        <span className="sr-only" role="status">
          {second
            ? "Evidence comparison ready."
            : first.data.kind === "decision"
              ? "Saved decision opened."
              : "Saved database report opened."}
        </span>
      )}
      {first && second ? (
        <EvidenceChanges first={first} second={second} />
      ) : first?.data.kind === "database" ? (
        <SavedTrials name={first.name} data={first.data} />
      ) : (
        <div className="dc-grid">
          <section className="dc-card" aria-live="polite">
            {stored && checkpoint ? (
              <>
                <span className="dc-kicker">
                  <FileCheck2 />{" "}
                  {selection
                    ? "Verified saved review"
                    : "Earlier format · Limited evidence"}
                </span>
                <h2>Candidate blocked</h2>
                <p className="rr-filename">
                  <bdi>{first?.name}</bdi>
                </p>
                <div className="dc-line">
                  <b>Exposure</b>
                  <span>
                    {checkpoint.percent}% · {usd(checkpoint.delta)} excess
                  </span>
                </div>
                {selection ? (
                  <>
                    <div className="dc-line">
                      <b>Comparison</b>
                      <span>
                        {selection.combined ? "Same order" : "Separate orders"}
                      </span>
                    </div>
                    {selectedChecks(selection.total).map((c) => (
                      <div key={c.probe} className="dc-line">
                        <b>{c.label}</b>
                        <strong
                          className={
                            c.outcome === "FAIL"
                              ? "dc-bad"
                              : c.selected
                                ? "dc-good"
                                : ""
                          }
                        >
                          {c.outcome}
                        </strong>
                      </div>
                    ))}
                    <p>
                      Restoring replaces the current walkthrough. Run the
                      controls again for a fresh export.
                    </p>
                    <button onClick={() => restore(selection)}>
                      Restore review <ArrowRight />
                    </button>
                  </>
                ) : (
                  <p>
                    This earlier export omitted the selected checks and order
                    comparison. Those choices are unknown. Start a new review to
                    record them.
                  </p>
                )}
              </>
            ) : (
              <>
                <span className="dc-kicker">
                  <FileCheck2 /> File requirements
                </span>
                <h2>What gets checked?</h2>
                <p>
                  The checker compares Git revisions, the order trace, the
                  rollout checkpoint and all three repair results with the
                  recorded case.
                </p>
                <p>
                  New files also include the exact selection of tests. A skipped
                  check remains distinct from a failure.
                </p>
                <p>
                  For PostgreSQL reports the checker reconstructs the two
                  writes, expected credits and remaining balance in each of 12
                  trials. Every trial must record a wait.
                </p>
                <p>Maximum size 32 KiB per file.</p>
              </>
            )}
          </section>
          <section className="dc-card dc-deep">
            <span className="dc-kicker">
              <ShieldCheck /> Independent verification
            </span>
            {stored && (
              <>
                <h2>Three recorded controls matched</h2>
                {baseline.map((r) => (
                  <div className="dc-line" key={r.case}>
                    <span>{r.input.requests.map(usd).join(" + ")}</span>
                    <strong>
                      {usd(r.expected.reduce((a, b) => a + b, 0))} posted
                    </strong>
                  </div>
                ))}
                {stored.checksum && (
                  <details>
                    <summary>Review checksum · SHA-256</summary>
                    <code className="rr-hash">{stored.checksum}</code>
                  </details>
                )}
              </>
            )}
            <h2>Verify from the terminal</h2>
            <p>
              From the project root, run this command with the path to the saved
              file. Only Python is required.
            </p>
            <code className="rr-hash">
              python3 -m scripts.check_review PAYMENT-482-review.json
            </code>
            <p>
              A match establishes consistency with this synthetic benchmark. It
              cannot identify the author or authorize deployment.
            </p>
          </section>
        </div>
      )}
    </>
  );
}
