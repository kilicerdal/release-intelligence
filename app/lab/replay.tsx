import { useState } from "react";
import { ArrowRight, Play, RotateCcw, ShieldCheck } from "lucide-react";
import { usd } from "../release";
import {
  type Proof,
  type Archive,
  CasePicker,
  Intro,
  Table,
  Status,
  ReadingTable,
  Save,
  CopyText,
  useAction,
} from "./shared";
import { SignOff } from "./receipt";
export function Replay({ id, data }: { id: number; data: Archive }) {
  const base = data.observations.examples.find((e) => e.case === id)!.evidence;
  const [amount, set] = useState(String(base.input.amount)),
    [events, schedule] = useState(base.input.timeouts),
    [balance, include] = useState(true),
    [proof, show] = useState<Proof | undefined>(base),
    [kind, language] = useState("pytest"),
    [live, ran] = useState(false);
  const { call, busy, error } = useAction();
  function run() {
    call<Proof>(
      "execute",
      {
        case: id,
        scenario: {
          amount: Number(amount),
          timeouts: events,
          checks: [
            "statuses",
            "debits",
            "state",
            "identity",
            ...(balance ? ["balance"] : []),
          ],
        },
      },
      (d) => {
        show(d);
        ran(true);
      },
    );
  }
  const r = proof?.runs[0];
  return (
    <>
      <div className="rl-between">
        <CasePicker
          value={id}
          disabled={busy}
          change={(n) => {
            location.hash = "replay/" + n;
          }}
        />
        <span className="rl-meta">
          <ShieldCheck />
          Fresh in-memory API accounts
        </span>
      </div>
      <section className="rl-two rl-split">
        <div className="rl-pad">
          <Intro over="Scenario builder" title="Test the assertion">
            Keep one payment ID. Choose the amount and the order of responses.
            Each run starts with $1,000.
          </Intro>
          <fieldset disabled={busy}>
            <label>
              Amount in cents
              <input
                min={1}
                max={200000}
                type="number"
                step={1}
                value={amount}
                onChange={(e) => {
                  set(e.target.value);
                  show(undefined);
                }}
              />
            </label>
            <small>Settlement attempts</small>
            {events.map((lost, i) => (
              <div key={i} className="rl-attempt">
                <b>{i + 1}</b>
                <select
                  aria-label={"Attempt " + (i + 1)}
                  value={String(lost)}
                  onChange={(e) => {
                    schedule(
                      events.map((b, j) =>
                        j === i ? e.target.value === "true" : b,
                      ),
                    );
                    show(undefined);
                  }}
                >
                  <option value="true">Lose confirmation</option>
                  <option value="false">Receive response</option>
                </select>
                <button
                  aria-label={"Remove attempt " + (i + 1)}
                  className="rl-text"
                  disabled={events.length === 1}
                  onClick={() => {
                    schedule(events.filter((_, j) => j !== i));
                    show(undefined);
                  }}
                >
                  Remove
                </button>
              </div>
            ))}
            <button
              className="rl-text"
              disabled={events.length >= 6}
              onClick={() => {
                schedule([...events, false]);
                show(undefined);
              }}
            >
              + Add attempt
            </button>
            <label className="rl-check">
              <input
                type="checkbox"
                checked={balance}
                onChange={() => {
                  include(!balance);
                  show(undefined);
                }}
              />
              Assert the final balance
            </label>
            <div className="rl-tools">
              <button
                onClick={run}
                disabled={
                  !Number.isInteger(Number(amount)) ||
                  Number(amount) < 1 ||
                  Number(amount) > 200000
                }
              >
                <Play />
                {busy ? "Running…" : "Run three versions"}
              </button>
              <button
                className="rl-text"
                onClick={() => {
                  set(String(base.input.amount));
                  schedule(base.input.timeouts);
                  include(true);
                  show(base);
                  ran(false);
                }}
              >
                <RotateCcw />
                Reset
              </button>
            </div>
          </fieldset>
          {error}
        </div>
        <div className="rl-pad" aria-live="polite">
          {proof && r ? (
            <>
              <Intro
                over={
                  live
                    ? "Executed now · Local API"
                    : "Recorded · Verified archive"
                }
                title={
                  proof.reproduced
                    ? "Defect reproduced"
                    : r.missing.length
                      ? "Evidence is incomplete"
                      : "No regression confirmed"
                }
              >
                {proof.reproduced
                  ? "The candidate fails, the repair passes, and the fault fails again on a fresh account."
                  : r.missing.length
                    ? "An omitted assertion cannot clear the change."
                    : "Try a different event order or amount. A passing example covers only that input."}
              </Intro>
              <Table
                titles={["Build", "Balance", "Debits", "Outcome"]}
                rows={proof.runs.map((v, i) => [
                  ["Candidate", "Repaired", "Reintroduced"][i],
                  usd(v.actual.balance),
                  v.actual.debits,
                  <Status key={i} value={v.outcome} />,
                ])}
              />
              <small>Candidate assertions</small>
              <ReadingTable result={r} />
              <p className="rl-hash">Artifact · {proof.artifact}</p>
              <Save data={proof} name={"case-" + id + ".json"} />
            </>
          ) : (
            <Intro over="Settings changed" title="Ready to replay">
              Run the scenario to collect fresh evidence. Only the specified
              payment operations can execute.
            </Intro>
          )}
        </div>
      </section>
      {proof && live && <SignOff key={proof.artifact} proof={proof} />}
      {proof?.drafts && Object.keys(proof.drafts).length > 0 && (
        <section className="rl-pad">
          <Intro over="Reviewer-controlled draft" title="Keep this regression">
            These fixed templates target the repaired API. Inspect the source
            before adding it to a test suite. Nothing is committed
            automatically.
          </Intro>
          <div className="rl-between">
            <select
              value={kind}
              aria-label="Test language"
              onChange={(e) => language(e.target.value)}
            >
              {Object.keys(proof.drafts).map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <div className="rl-tools">
              <CopyText value={proof.drafts[kind]} />
              <Save
                name={
                  kind === "pytest"
                    ? "test_regression.py"
                    : kind === "Playwright"
                      ? "regression.spec.ts"
                      : "DraftTest.java"
                }
                data={proof.drafts[kind]}
                caption="Download test"
              />
            </div>
          </div>
          <pre>{proof.drafts[kind]}</pre>
        </section>
      )}
      <div className="rl-between">
        <a href={"#review/" + id + "/study"}>
          Compare reviewers <ArrowRight />
        </a>
        <a href="#policy">
          Compare release policies <ArrowRight />
        </a>
      </div>
    </>
  );
}
