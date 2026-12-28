import { Critique } from "./critique";
import { useState, useEffect } from "react";
import { ArrowRight, FileLock2, RotateCcw } from "lucide-react";
import {
  type Diagnostic,
  type Reading,
  Intro,
  Next,
  Table,
  CopyText,
  Save,
  Status,
  labels,
  CasePicker,
  useAction,
} from "./shared";
import { request, usd } from "../release";

type Mode = "study" | "pilot" | "practice";
export type Packet = {
  prompt: string;
  response_schema: unknown;
  fingerprint: string;
  validator: string;
  omitted: string[];
  payload: {
    numbered_change: Record<string, string>;
    available: Record<string, { test: string; requirement: string }>;
    repo: string;
    pr: number;
    head: string;
    revision: string;
    requirement: string;
  };
};
type Session = { token: string; packet: Packet; products: string[] };
type Ballot = {
  groups: { test: string; label: string; lines: number[] }[];
  commitment: string;
};
type Answer = {
  test?: string;
  state: string;
  product: string;
  model: string;
  line?: number;
  source?: string;
  access: string;
  requirement?: string;
  raw?: string;
  ms?: number;
  digest?: string;
  mode?: string;
  prompt?: string;
  validator?: string;
};
type Result = {
  preference: string;
  answers: Answer[];
  commitment: string;
  correlated: boolean;
  cheapest: string | null;
  probes: Record<string, Reading>;
  costs: Record<string, number>;
  investigation: Diagnostic;
};
export function Blind({
  id,
  mode,
  dirty,
}: {
  id: number;
  mode: Mode;
  dirty: React.RefObject<boolean>;
}) {
  const [session, setSession] = useState<Session>(),
    [ballot, setBallot] = useState<Ballot>(),
    [result, setResult] = useState<Result>();
  const [attempt, reset] = useState(0),
    [failure, failed] = useState(""),
    [raw, write] = useState(""),
    [product, choose] = useState("ChatGPT"),
    [model, name] = useState(""),
    [submitted, add] = useState<string[]>([]);
  const { call, busy, error } = useAction();
  useEffect(() => {
    let active = true,
      token = "";
    const discard = () => {
      if (token) void request("lab/discard", { token }).catch(() => {});
    };
    request<Session>("lab/begin", { case: id, mode })
      .then((d) => {
        token = d.token;
        if (active) setSession(d);
        else discard();
      })
      .catch((e) => {
        if (active) failed(e.message);
      });
    return () => {
      active = false;
      discard();
    };
  }, [id, mode, attempt]);
  useEffect(() => {
    dirty.current =
      !result &&
      (!!raw.trim() ||
        !!model.trim() ||
        submitted.length > 0 ||
        !!ballot ||
        busy);
    return () => {
      dirty.current = false;
    };
  }, [result, raw, model, submitted, ballot, busy, dirty]);
  function clear() {
    if (
      dirty.current &&
      !window.confirm("Discard this unfinished review and start again?")
    )
      return;
    setSession(undefined);
    setBallot(undefined);
    setResult(undefined);
    failed("");
    write("");
    name("");
    add([]);
    choose("ChatGPT");
    reset((n) => n + 1);
  }
  if (failure)
    return (
      <section className="rl-pad">
        <p role="alert">{failure}</p>
        <button onClick={clear}>Retry</button>
      </section>
    );
  if (!session) return <p role="status">Preparing the review packet…</p>;
  const { packet, token } = session,
    p = packet.payload;
  const select = (n: number, m: string) => {
    if (
      dirty.current &&
      !window.confirm(
        "Discard this unfinished review and switch cases or sources?",
      )
    )
      return;
    dirty.current = false;
    location.hash = "review/" + n + "/" + m;
  };
  return (
    <>
      <div className="rl-between">
        <div className="rl-tools">
          <CasePicker
            value={id}
            change={(n) => select(n, mode)}
            disabled={busy}
          />
          <select
            aria-label="Review source"
            value={mode}
            disabled={busy}
            onChange={(e) => select(id, e.target.value)}
          >
            <option value="study">28-case study + manual</option>
            <option value="pilot">Four-case pilot · recorded</option>
            <option value="practice">Rules + manual only</option>
          </select>
        </div>
        <button className="rl-text" disabled={busy} onClick={clear}>
          <RotateCcw />
          Reset session
        </button>
      </div>
      <section className="rl-two rl-split">
        <div className="rl-pad">
          <Intro
            over={p.repo + " · PR #" + p.pr + " · Synthetic"}
            title="Which test would you run first?"
          >
            Compare anonymous suggestions. You have one test slot. The authors
            and observed results stay hidden until you choose.
          </Intro>
          <div className="rl-code">
            <div>
              SETTLEMENT.CONFIG <span>{p.head.slice(0, 10)}</span>
            </div>
            {Object.entries(p.numbered_change).map(([n, l]) => (
              <code key={n}>
                <span>{n}</span>
                {l}
              </code>
            ))}
          </div>
          <p>{p.requirement}</p>
          <details>
            <summary>{Object.keys(p.available).length} available tests</summary>
            {Object.entries(p.available).map(([k, t]) => (
              <div className="rl-item" key={k}>
                <b>
                  {labels[k]} · {t.requirement}
                </b>
                <p>{t.test}</p>
              </div>
            ))}
          </details>
          {mode === "pilot" ? (
            <p className="rl-note">
              Selected after inspection. These recordings used an earlier prompt
              and validator. Compare them separately from the 28-case study.
            </p>
          ) : (
            <details>
              <summary>Packet, schema and privacy</summary>
              <p>
                Only the text below is offered for copying. Nothing is sent
                automatically. Pasting into an assistant shares this text with
                that service.
              </p>
              <p className="rl-note">Excluded · {packet.omitted.join(" · ")}</p>
              <pre>{packet.prompt}</pre>
              <div className="rl-tools">
                <CopyText value={packet.prompt} caption="Copy packet" />
                <Save
                  data={packet.response_schema}
                  name="response.schema.json"
                  caption="Response schema"
                />
              </div>
              <p className="rl-hash">
                {packet.validator} · {packet.fingerprint}
              </p>
            </details>
          )}
        </div>
        <div className="rl-pad">
          {!ballot ? (
            <>
              <Intro over="01 / Collect" title="Keep the answers independent">
                {mode === "practice"
                  ? "Start with the rules baseline and add a reviewer."
                  : "The rules and two local model responses are ready. Equivalent answers appear together."}{" "}
                Names stay hidden until you record a preference.
              </Intro>
              {mode !== "pilot" && (
                <details>
                  <summary>Add a manual response</summary>
                  <p>
                    Use a separate conversation with each assistant. Imported
                    origins and model names are self-reported.
                  </p>
                  <label>
                    Destination
                    <select
                      value={product}
                      onChange={(e) => choose(e.target.value)}
                    >
                      {session.products.map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                  <div className="rl-tools">
                    <CopyText
                      value={packet.prompt}
                      caption={"Copy for " + product}
                    />
                    <Save
                      data={packet.prompt}
                      name={"PR-" + p.pr + ".txt"}
                      caption="Prompt"
                    />
                  </div>
                  {product === "GitHub Copilot" && (
                    <p className="rl-note">
                      Use an isolated synthetic workspace. The reply must
                      reference this PR revision. You can download a regression
                      draft after a successful replay.
                    </p>
                  )}
                  {product === "Codex" && (
                    <p className="rl-note">
                      Use a separate read-only session with this packet and the
                      response schema. API execution is disabled.
                    </p>
                  )}
                  <label>
                    Model, if disclosed
                    <input
                      maxLength={80}
                      value={model}
                      onChange={(e) => name(e.target.value)}
                      placeholder="unknown"
                    />
                  </label>
                  <label>
                    JSON reply
                    <textarea
                      rows={4}
                      maxLength={4096}
                      value={raw}
                      onChange={(e) => write(e.target.value)}
                      spellCheck={false}
                    />
                  </label>
                  <button
                    disabled={busy || !raw || submitted.includes(product)}
                    onClick={() =>
                      call(
                        "submit",
                        {
                          token,
                          answer: { product, model: model || "unknown", raw },
                        },
                        () => {
                          add([...submitted, product]);
                          write("");
                          name("");
                        },
                      )
                    }
                  >
                    <FileLock2 />
                    Validate and store
                  </button>
                </details>
              )}
              {submitted.length > 0 && (
                <p role="status" className="rl-note">
                  Stored · {submitted.join(", ")}
                </p>
              )}
              <button
                disabled={busy}
                onClick={() => {
                  if (
                    (raw.trim() || model.trim()) &&
                    !window.confirm(
                      "Your unsubmitted reply will be discarded. Continue without it?",
                    )
                  )
                    return;
                  call<Ballot>("seal", { token }, (value) => {
                    write("");
                    name("");
                    setBallot(value);
                  });
                }}
              >
                Seal and compare <ArrowRight />
              </button>
              <p className="rl-note">
                Temporary practice session · 30 minutes. Reset clears manual
                submissions.
              </p>
            </>
          ) : !result ? (
            <>
              <Intro
                over="02 / Anonymous recommendations"
                title="Record your preference"
              >
                Each choice runs against the same candidate. Rejected answers
                are excluded. You can also reject every suggestion.
              </Intro>
              {ballot.groups.map((g, i) => (
                <button
                  className="rl-option"
                  key={g.test}
                  disabled={busy}
                  onClick={() =>
                    call<Result>("choose", { token, pick: g.test }, setResult)
                  }
                >
                  <span>{String.fromCharCode(65 + i)}</span>
                  <div>
                    <b>{g.label}</b>
                    <p>
                      {g.lines.length
                        ? "Source line " + g.lines.join(", ")
                        : "No supporting citation"}
                    </p>
                  </div>
                  <ArrowRight />
                </button>
              ))}
              <button
                className="rl-text"
                disabled={busy}
                onClick={() =>
                  call<Result>("choose", { token, pick: "neither" }, setResult)
                }
              >
                Request different evidence
              </button>
              <p className="rl-hash">
                Sealed · {ballot.commitment.slice(0, 24)}
              </p>
            </>
          ) : (
            <>
              <Intro
                over="03 / Revealed"
                title={
                  result.cheapest
                    ? "A test exposed the defect"
                    : "The selections missed the defect"
                }
              >
                Your preference ·{" "}
                {labels[result.preference] || "Different evidence"}.{" "}
                {result.cheapest
                  ? "Lowest settlement call count among revealing tests · " +
                    labels[result.cheapest] +
                    "."
                  : "The separate diagnostic below checks what the suggestions missed."}
              </Intro>
              {result.answers.map((a, i) => (
                <div className="rl-item" key={i}>
                  <div className="rl-between">
                    <b>{a.product === "Ollama" ? a.model : a.product}</b>
                    <Status value={a.state} />
                  </div>
                  <p>
                    {a.test
                      ? labels[a.test] +
                        " · " +
                        a.requirement +
                        (a.line ? " · line " + a.line : "")
                      : "No validated choice"}
                  </p>
                  <p className="rl-note">
                    {a.access}
                    {a.ms ? " · " + (a.ms / 1000).toFixed(2) + " s" : ""}
                  </p>
                  {a.raw && (
                    <details>
                      <summary>Inspect response</summary>
                      <pre>{a.raw}</pre>
                      <p className="rl-hash">
                        {a.model} · {a.validator || packet.validator}{" "}
                        {a.digest || ""}
                      </p>
                      {a.prompt && <pre>{a.prompt}</pre>}
                    </details>
                  )}
                </div>
              ))}
              {result.correlated && (
                <p>Matching model identifiers may yield correlated answers.</p>
              )}
              <div className="rl-tools">
                <Save
                  data={{ ...result, packet, mode }}
                  name={"review-" + id + ".json"}
                />
                <Next href={"#replay/" + id}>Run counterexample</Next>
              </div>
            </>
          )}
          {error}
        </div>
      </section>
      {result && (
        <>
          <section className="rl-pad">
            <Intro
              over="Independent diagnostic"
              title={labels[result.investigation.request]}
            >
              {result.investigation.reason} · {result.investigation.decision}.
              This diagnostic is scored separately from the first choice.
            </Intro>
            <Table
              titles={["Test", "Origin", "Settle calls", "Balance", "Result"]}
              rows={[
                ...Object.entries(result.probes).map(([k, v]) => [
                  labels[k],
                  "Selection",
                  v.actual.statuses.join(" → "),
                  usd(v.actual.balance),
                  <Status key={k} value={v.outcome} />,
                ]),
                ...result.investigation.diagnostics.map((d) => [
                  labels[result.investigation.request],
                  "Diagnostic",
                  d.actual.statuses.join(" → "),
                  usd(d.actual.balance),
                  <Status key="diag" value={d.outcome} />,
                ]),
              ]}
            />
            <details>
              <summary>Evidence log · two reads and one diagnostic</summary>
              <pre>{JSON.stringify(result.investigation, null, 2)}</pre>
            </details>
          </section>
          <Critique dirty={dirty} token={token} packet={packet} />
        </>
      )}
    </>
  );
}
