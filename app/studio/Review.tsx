import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ClipboardCheck,
  CodeXml,
  BriefcaseBusiness,
  Check,
  Circle,
  X,
  Compass,
} from "lucide-react";
import {
  money,
  opening,
  replay,
  variants,
  names,
  type Variant,
  type Scenario,
} from "./model";

export const roles = [
  {
    id: "executive",
    name: "Executive",
    icon: BriefcaseBusiness,
    focus: "Assess customer impact and decide whether to release.",
    title: "How much is at stake?",
    cue: "Compare the actual balance with the intended debit.",
  },
  {
    id: "developer",
    name: "Developer",
    icon: CodeXml,
    focus: "Trace the retry key and inspect both repairs.",
    title: "Where does the retry go wrong?",
    cue: "Look for the point where the same payment gets a second identity.",
  },
  {
    id: "qa",
    name: "QA engineer",
    icon: ClipboardCheck,
    focus: "Build a regression suite that distinguishes both faults.",
    title: "Which checks earn a release?",
    cue: "Choose checks that fail on the candidate and on the partial repair.",
  },
] as const;
export type Role = (typeof roles)[number]["id"];
export type Destination =
  | Role
  | "impact"
  | "decision"
  | "simulator"
  | "challenge"
  | "architecture"
  | "report";
export function Introduction({
  start,
  close,
  choice,
}: {
  start: (r: Role) => void;
  close: () => void;
  choice: boolean;
}) {
  return (
    <>
      <div className="st-row">
        <span className="st-eyebrow">Guided review · 3 steps</span>
        <button aria-label="Close guide" className="st-dismiss" onClick={close}>
          <X />
        </button>
      </div>
      <h2 id="st-guide-title">Choose a perspective.</h2>
      <p>
        Start with your release vote, explore the same payment from your role,
        then prepare a decision brief. You can switch roles at any time.
      </p>
      <div className="st-roles">
        {roles.map(({ name, id, icon: Icon, focus }) => (
          <button key={id} onClick={() => start(id)}>
            <Icon />
            <span>
              <b>{name}</b>
              <small>{focus}</small>
            </span>
            <ArrowRight />
          </button>
        ))}
      </div>
      <p>
        {choice
          ? "Your existing vote and scenario will carry over."
          : "No sign-in. All choices stay in this tab."}
      </p>
    </>
  );
}
export function Trail({
  role,
  selected,
  tab,
  go,
  end,
}: {
  role: Role;
  selected: boolean;
  tab: Destination;
  go: (d: Destination) => void;
  end: () => void;
}) {
  const who = roles.find((r) => r.id === role)!;
  const steps = [
    ["decision", "Vote"],
    [role, "Investigate"],
    ["report", "Brief"],
  ] as const;
  const step = tab === "report" ? 2 : tab === "decision" ? 0 : 1;
  const target =
    step === 0
      ? selected
        ? role
        : "decision"
      : step === 2
        ? selected
          ? null
          : "decision"
        : tab === role
          ? "report"
          : role;
  return (
    <div className="st-guidance">
      <div className="st-row">
        <b>
          <Compass />
          {who.name} review
        </b>
        <button className="st-text" onClick={end}>
          End guide <X />
        </button>
      </div>
      <div
        className="st-guidance-steps"
        role="group"
        aria-label="Guided review"
      >
        {steps.map(([id, label], i) => (
          <button
            key={id}
            onClick={() => go(id)}
            aria-current={i === step ? "step" : undefined}
          >
            {i + 1} · {label}
          </button>
        ))}
      </div>
      <div className="st-row">
        <p>
          {step === 0
            ? selected
              ? "Your vote is recorded in this tab. Open your role view to investigate."
              : "Choose an action below to reveal the diagnostic."
            : step === 1
              ? who.cue
              : "Choose your recommendation below. It will appear in your PDF."}
        </p>
        {target && target !== tab && (
          <button className="st-primary" onClick={() => go(target)}>
            {target === "decision"
              ? "Cast vote"
              : target === "report"
                ? "Prepare brief"
                : "Open role view"}
            <ArrowRight />
          </button>
        )}
      </div>
    </div>
  );
}

const examples = [
  { amount: 2500, lost: 0, retry: true, title: "Normal confirmation" },
  { amount: 2500, lost: 1, retry: true, title: "Retry $25" },
  { amount: 50001, lost: 1, retry: true, title: "Retry $500.01" },
  { amount: 100001, lost: 0, retry: true, title: "Insufficient funds" },
] as const;
const snippet: Record<Variant, [string, string, string]> = {
  original: [
    "bank/settlement.py",
    "key = f\"{transfer['id']}:{transfer['attempts']}\"",
    "A fresh attempt number changes the key. A previously posted transfer can pass the debit check a second time.",
  ],
  stable: [
    "bank/previous.py",
    'if transfer["amount"] > account["balance"]:\n    raise HTTPException(409, "Insufficient funds")\n…\nkey = transfer["id"]',
    "The key is stable, but the funds check runs first. A payment above half the opening balance can block its own retry.",
  ],
  repaired: [
    "bank/repaired.py",
    'key = transfer["id"]\nif key not in account["debits"]:\n    if transfer["amount"] > account["balance"]:\n        …',
    "The account lock covers lookup and posting. The funds check applies only to a new debit. An existing debit can be confirmed.",
  ],
};
function verdict(s: Scenario, build: Variant) {
  const row = replay(s, build).at(-1)!;
  const decline = s.amount > opening;
  return (
    row.status === (decline ? 409 : 200) &&
    row.balance === (decline ? opening : opening - s.amount) &&
    row.debits === (decline ? 0 : 1) &&
    row.state === (decline ? "pending" : "settled")
  );
}
export function Perspective({
  role,
  go,
  scenario,
  configure,
  offline,
  plan,
  test,
}: {
  role: Role;
  go: (v: Destination) => void;
  scenario: Scenario;
  configure: (s: Scenario) => void;
  offline: boolean;
  plan: number[];
  test: (indices: number[]) => void;
}) {
  const who = roles.find((r) => r.id === role)!;
  const [build, pick] = useState<Variant>("original");
  const candidate = replay(scenario, "original").at(-1)!;
  const expected = replay(scenario, "repaired").at(-1)!;
  const gap = expected.balance - candidate.balance;
  const paths = variants.map((id) => ({ id, events: replay(scenario, id) }));
  // A rejected high-value retry fails on two builds but exposes only one fault.
  const duplicate = plan.some(
    (i) => replay(examples[i], "original").at(-1)!.debits > 1,
  );
  const rejected = plan.some((i) => {
    const event = replay(examples[i], "stable").at(-1)!;
    return event.status === 409 && event.debits === 1;
  });
  const link =
    role === "qa"
      ? ["/benchmarks", "Inspect mutation results"]
      : role === "developer"
        ? ["/signals#contract", "Inspect contract changes"]
        : ["/signals", "Inspect release history"];
  return (
    <div className="st-perspective">
      <div className="st-headline">
        <div>
          <div className="st-eyebrow">Northstar · Simulated PR #184</div>
          <h2>{who.title}</h2>
        </div>
        <p>{who.focus} The original nine checks remain unchanged.</p>
      </div>
      <div
        role="group"
        aria-label="Reviewer perspective"
        className="st-role-switch"
      >
        {roles.map(({ id, name, icon: Icon }) => (
          <button key={id} aria-pressed={id === role} onClick={() => go(id)}>
            <Icon />
            {name}
          </button>
        ))}
      </div>
      {role !== "qa" && (
        <div className="st-panel st-data">
          <div className="st-row">
            <h3>One payment · {money(scenario.amount)}</h3>
            <div className="st-examples">
              {examples.slice(1, 3).map(({ amount, lost, retry, title }) => (
                <button
                  key={title}
                  aria-pressed={
                    scenario.amount === amount &&
                    scenario.lost === lost &&
                    scenario.retry === retry
                  }
                  onClick={() => configure({ amount, lost, retry })}
                >
                  {title}
                </button>
              ))}
            </div>
          </div>
          <p>
            {scenario.lost
              ? scenario.retry
                ? "Retry after each timeout"
                : "Stop after the first timeout"
              : "No lost confirmations"}{" "}
            · Starting balance {money(opening)}
          </p>
          <div className="st-ledger">
            {paths.map(({ id, events }) => {
              const last = events.at(-1)!;
              return (
                <div key={id}>
                  <div className="st-eyebrow">{names[id]}</div>
                  <b>{money(last.balance)}</b>
                  <span>
                    {events
                      .slice(1)
                      .map((e) => e.status)
                      .join(" → ")}{" "}
                    · {last.state}
                  </span>
                </div>
              );
            })}
          </div>
          {role === "executive" ? (
            <div
              aria-live="polite"
              className={
                "st-exposure " +
                (gap || expected.status !== candidate.status ? "st-risk" : "")
              }
            >
              <b>
                {gap
                  ? money(gap) + " excess debit per affected payment"
                  : expected.status !== candidate.status
                    ? "Same balance, different customer outcome"
                    : "No balance difference in this scenario"}
              </b>
              <p>
                {gap
                  ? "The candidate posted " +
                    candidate.debits +
                    " debits for the same payment. The affected customer count is unknown."
                  : expected.status !== candidate.status
                    ? "The money moved once. The customer still saw a rejection when asking for confirmation."
                    : "The separate diagnostic still demonstrates a retry defect."}{" "}
                Hold the change until both the duplicate debit and rejected
                retry have passing evidence.
              </p>
            </div>
          ) : (
            <>
              <div
                className="st-examples"
                role="group"
                aria-label="Inspect implementation"
              >
                {variants.map((id) => (
                  <button
                    key={id}
                    aria-pressed={id === build}
                    onClick={() => pick(id)}
                  >
                    {names[id]}
                  </button>
                ))}
              </div>
              <div className="st-source" aria-live="polite">
                <b>{snippet[build][0]} · excerpt</b>
                <pre>{snippet[build][1]}</pre>
                <p>{snippet[build][2]}</p>
              </div>
            </>
          )}
        </div>
      )}
      {role === "qa" && (
        <div className="st-panel st-data">
          <h3>Build your regression set</h3>
          <p>
            Toggle probes to expose both known faults. Each verifies the final
            status, balance, debit count and state against the settlement
            requirement.
          </p>
          <div className="st-checkgrid">
            <div>Include test</div>
            {variants.map((v) => (
              <div key={v}>{names[v]}</div>
            ))}
            {examples.map((s, i) => (
              <div key={i} className="st-probe">
                <button
                  aria-pressed={plan.includes(i)}
                  onClick={() =>
                    test(
                      plan.includes(i)
                        ? plan.filter((n) => n !== i)
                        : [...plan, i],
                    )
                  }
                >
                  {plan.includes(i) ? <Check /> : <Circle />}
                  {s.title}
                </button>
                {variants.map((b) => (
                  <span
                    key={b}
                    className={
                      plan.includes(i) && !verdict(s, b) ? "st-failed" : ""
                    }
                  >
                    {!plan.includes(i)
                      ? "Off"
                      : verdict(s, b)
                        ? "Pass"
                        : "Fail"}
                  </span>
                ))}
              </div>
            ))}
          </div>
          <div aria-live="polite" className="st-exposure">
            <b>
              {Number(duplicate) + Number(rejected)} of 2 faults exposed ·{" "}
              {plan.length} {plan.length === 1 ? "test" : "tests"} selected
            </b>
            <p>
              {duplicate && rejected
                ? "The selected checks distinguish the defective candidate and the partial repair. Both pass on the full repair."
                : duplicate
                  ? "Add a retry above half the opening balance."
                  : rejected
                    ? "Both failures show a rejected retry. Add a small payment that can post twice."
                    : "A normal confirmation can pass on all three builds. Try a lost response."}
            </p>
          </div>
        </div>
      )}
      <div className="st-end">
        <button onClick={() => go("simulator")}>
          Run simulator <ArrowRight />
        </button>
        {!offline && (
          <a href={link[0]}>
            {link[1]}
            <ArrowUpRight />
          </a>
        )}
        <button className="st-primary" onClick={() => go("report")}>
          Review report <ArrowRight />
        </button>
      </div>
    </div>
  );
}
