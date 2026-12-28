import replies from "../../evaluation/v12.2/template/review-replies.json";
import refunds from "../../evaluation/v14/race.json";
import { checked } from "../decision/race-plan";
import { centsFor } from "./evidence14";

export const repository = "https://github.com/kilicerdal/release-intelligence";
// Immutable public sources for the original experiments. Keep the synthetic
// Java build revisions separate from the repository that hosts the records.
const snapshot = "70349e67b9a913e636b167fb3073023f8eac30d5";
function link(label: string, file: string, lines: string) {
  return {
    label,
    file,
    lines,
    url: repository + "/blob/" + snapshot + "/" + file + "#" + lines,
  };
}
function source(label: string, file: string, lines: string, pointer: string) {
  return { ...link(label, "evaluation/" + file, lines), pointer };
}
const rebate = "v12.11/rebate.json";
const green = source("Original tests", rebate, "L38-L104", "/runs/1");
const failed = source("Failing test", rebate, "L127-L198", "/runs/3");
const repaired = source("Repaired build", rebate, "L199-L257", "/runs/4");
const assertion = source(
  "Mutation results",
  "v13.3/strength.json",
  "L86-L170",
  "/cases/REBATE-7",
);
const position = refunds.findIndex(
  (row) =>
    row.first === "Wallet" &&
    row.schedule === "wait" &&
    row.policy === "candidate",
);
const receipt = checked(
  { first: "Wallet", schedule: "wait", policy: "candidate" },
  refunds[position],
);
if (receipt.schedule !== "wait")
  throw Error("Expected the waiting refund record");
export const sequence = receipt;
const refund = source(
  "PostgreSQL journal",
  "v14/race.json",
  "L2-L51",
  "/" + position,
);
const reply = replies.findIndex(
  ({ response }) => JSON.parse(response).cite === "B74709",
);
export const rawProposal = replies[reply].response;
export const proposal: { value: number; expected: number } =
  JSON.parse(rawProposal);
export const bill = centsFor(proposal.value);
const suggestion = source(
  "Recorded model reply",
  "v12.2/template/review-replies.json",
  "L9",
  "/" + reply + "/response",
);

const cli = link(
  "Python · Check the release policy",
  "scripts/regression129.py",
  "L50-L111",
);
const tie = link(
  "Java · Assert the 11¢ rebate",
  "evaluation/v15.0/rebate/RebateTest.java",
  "L15-L19",
);
const generate = link(
  "Python · Calculate the expected amount",
  "scripts/regression_replay.py",
  "L157-L178",
);
const verify = link(
  "TypeScript · Verify the refund journal",
  "app/decision/race-plan.ts",
  "L338-L349",
);

export const observations = [
  {
    id: "evidence-build",
    label: "Trace the two passing tests",
    title: "Why do two passing tests still block release?",
    sources: [green, failed, repaired],
    code: [
      link(
        "Java · Round the rebate",
        "evaluation/v12.11/rebate/candidate/Rebate.java",
        "L6-L10",
      ),
      tie,
      generate,
      cli,
      link(
        "TypeScript · Compare release decisions",
        "app/architecture/Trace.tsx",
        "L39-L69",
      ),
    ],
  },
  {
    id: "evidence-assertion",
    label: "Compare the two JUnit methods",
    title: "The same test ran. Only one version checked the answer.",
    sources: [assertion, failed, repaired],
    code: [
      tie,
      generate,
      link(
        "Python · Remove the assertion and retest",
        "scripts/regression_strength.py",
        "L109-L134",
      ),
    ],
  },
  {
    id: "evidence-refund",
    label: "Read the refund journal",
    title: "Where did the extra $10 go?",
    sources: [refund],
    code: [
      link(
        "Python · Coordinate two writers",
        "assurance/field/race14.py",
        "L91-L126",
      ),
      link(
        "Python · Compare the SQL updates",
        "assurance/field/refunds.py",
        "L82-L101",
      ),
      verify,
    ],
  },
  {
    id: "evidence-bill",
    label: "Check the model’s arithmetic",
    title: "Which expectation catches the billing error?",
    sources: [suggestion],
    code: [
      link(
        "TypeScript · Recalculate the bill",
        "app/challenge/evidence14.ts",
        "L88-L103",
      ),
      link(
        "Python · Reproduce both billing programs",
        "assurance/challenge/design.py",
        "L41-L51",
      ),
    ],
  },
  {
    id: "evidence-decision",
    label: "Inspect the release conditions",
    title: "What still needs to be proved?",
    sources: [repaired, suggestion, refund],
    code: [
      link(
        "Java · Restore half-up rounding",
        "evaluation/v12.11/rebate/repair/Rebate.java",
        "L6-L10",
      ),
      cli,
      verify,
    ],
  },
] as const;

export function traceFor(index: number) {
  const { id, sources, code } = observations[index];
  return { offline: "#" + id, dashboard: "/challenge#" + id, sources, code };
}
export function observationFor(view: string) {
  return observations.find(({ id }) => id === view);
}
