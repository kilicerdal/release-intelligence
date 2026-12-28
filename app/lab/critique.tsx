import { useState, useEffect } from "react";
import { ScanSearch } from "lucide-react";
import { type Packet } from "./review";
import { type Proof, CopyText, ReadingTable, useAction } from "./shared";
export function Critique({
  token,
  packet,
  dirty,
}: {
  token: string;
  packet: Packet;
  dirty: React.RefObject<boolean>;
}) {
  const [raw, write] = useState(""),
    [result, set] = useState<{
      verdict: string;
      reason?: string;
      evidence?: Proof;
    }>();
  const { call, error, busy } = useAction();
  useEffect(() => {
    dirty.current = !!raw.trim() && !result;
    return () => {
      dirty.current = false;
    };
  }, [raw, result, dirty]);
  const prompt =
    packet.prompt.split("\n").slice(1).join("\n") +
    "\nSeparate critique task. Find one concrete counterexample to the proposed settlement behavior. Give the correct expected final state and one invariant that may fail. Return only JSON in this form with a positive integer amount in cents, up to six timeout flags and an invariant of statuses, balance, debits, identity or state. Example structure " +
    JSON.stringify({
      revision: packet.payload.revision,
      scenario: { amount: 2500, timeouts: [true, false] },
      expected_state: "settled",
      invariant: "balance",
    });
  return (
    <section className="rl-pad">
      <details>
        <summary>Challenge the result with Claude or another reviewer</summary>
        <p>
          This is a separate, manually imported critique. Use the same synthetic
          change. Untestable claims carry no decision weight.
        </p>
        <pre>{prompt}</pre>
        <CopyText value={prompt} caption="Copy critique prompt" />
        <label>
          Counterexample JSON
          <textarea
            maxLength={4096}
            value={raw}
            onChange={(e) => {
              set(undefined);
              write(e.target.value);
            }}
          />
        </label>
        <button
          disabled={!raw || busy}
          onClick={() => call("critique", { token, raw }, set)}
        >
          <ScanSearch />
          Verify claim
        </button>
        {error}
        {result && (
          <div role="status">
            <h3>{result.verdict}</h3>
            <p>{result.reason}</p>
            {result.evidence && (
              <ReadingTable result={result.evidence.runs[0]} />
            )}
          </div>
        )}
      </details>
    </section>
  );
}
