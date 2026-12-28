import { useEffect, useRef, useState } from "react";

function draw() {
  const [amount, offset] = crypto.getRandomValues(new Uint32Array(2));
  return { units: 401 + (amount % 4100), shift: offset % 2 === 0 ? 0 : -4 };
}

export default function BlindChallenge() {
  const [caseData, setCase] = useState<ReturnType<typeof draw>>();
  const [answer, pick] = useState("");
  const first = useRef<HTMLButtonElement>(null);
  const next = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (caseData) (answer ? next : first).current?.focus();
  }, [answer, caseData]);
  const correct = caseData ? 50 * 7 + 50 * 11 + (caseData.units - 100) * 17 : 0;
  const given = correct + (caseData?.shift ?? 0);
  const expected = correct === given ? "PASS" : "HOLD";
  return (
    <>
      <h2>Would you trust a passing test?</h2>
      <p>
        Try a fresh meter reading. The application and test always agree. Check
        the rule before you decide. Practice stays in this view.
      </p>
      <article aria-label="Blind practice">
        <small>Utility bill · Synthetic · All amounts in cents</small>
        <h3 id="blind-rule">
          Charge the first 50 units at 7¢ each, the next 50 at 11¢ and all
          remaining units at 17¢.
        </h3>
        {caseData && (
          <>
            <p id="blind-receipt">
              <strong>{caseData.units} units</strong> · Program {given}¢ · Test{" "}
              {given}¢
            </p>
            <div className="ai-choice">
              {["PASS", "HOLD"].map((a) => (
                <button
                  key={a}
                  aria-describedby="blind-rule blind-receipt"
                  ref={a === "PASS" ? first : undefined}
                  disabled={!!answer}
                  aria-pressed={a === answer}
                  onClick={() => pick(a)}
                >
                  {a}
                </button>
              ))}
            </div>
          </>
        )}
        <p role="status" id="blind-ruling">
          {answer && caseData && (
            <>
              <strong>
                {expected === answer ? "Correct" : "Check the calculation"} ·{" "}
                {expected}
              </strong>
              <br />
              350 + 550 + {caseData.units - 100} × 17 = {correct}¢.{" "}
              {correct === given
                ? "Both amounts match the rule."
                : "Both amounts are four cents short."}
            </>
          )}
        </p>
        {(!caseData || answer) && (
          <button
            ref={next}
            aria-describedby={answer ? "blind-ruling" : "blind-rule"}
            onClick={() => {
              setCase(draw());
              pick("");
            }}
          >
            {answer ? "Try another" : "Generate a receipt"}
          </button>
        )}
      </article>
      <details>
        <summary>Run a private model comparison locally</summary>
        <p>
          From the project root, generate 24 cases with separate answer and
          prompt files. Register only participants you can actually test.
        </p>
        <code>
          .venv/bin/python -m scripts.blind153 prepare .local/fresh qwen human
        </code>
        <p>
          Keep the printed digest and share only outbox/prompt.txt. Record each
          first reply before scoring. Follow docs/AI153.md for the commands. The
          script makes no network or model calls.
        </p>
      </details>
    </>
  );
}
