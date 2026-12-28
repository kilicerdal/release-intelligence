import replies from "../../evaluation/v12.2/template/review-replies.json";
import refunds from "../../evaluation/v14/race.json";
import { checked } from "../decision/race-plan";
import { centsFor } from "./evidence14";

// Addresses are relative to the source archive. Each pointer selects the same
// observation shown on screen, without embedding local paths or session IDs.
function source(file: string, pointer: string) {
  return { file: "evaluation/" + file, pointer };
}
const build = (index: number) => source("v12.11/rebate.json", "/runs/" + index);
const assertion = source("v13.3/strength.json", "/cases/REBATE-7");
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
const refund = source("v14/race.json", "/" + position);
const reply = replies.findIndex(
  ({ response }) => JSON.parse(response).cite === "B74709",
);
export const rawProposal = replies[reply].response;
export const proposal: { value: number; expected: number } =
  JSON.parse(rawProposal);
export const bill = centsFor(proposal.value);
const suggestion = source(
  "v12.2/template/review-replies.json",
  "/" + reply + "/response",
);

export const observations = [
  {
    id: "evidence-build",
    label: "Trace the two passing tests",
    title: "Why do two passing tests still block release?",
    sources: [build(1), build(3), build(4)],
  },
  {
    id: "evidence-assertion",
    label: "Compare the two JUnit methods",
    title: "The same test ran. Only one version checked the answer.",
    sources: [assertion, build(3), build(4)],
  },
  {
    id: "evidence-refund",
    label: "Read the refund journal",
    title: "Where did the extra $10 go?",
    sources: [refund],
  },
  {
    id: "evidence-bill",
    label: "Check the model’s arithmetic",
    title: "Which expectation catches the billing error?",
    sources: [suggestion],
  },
  {
    id: "evidence-decision",
    label: "Inspect the release conditions",
    title: "What still needs to be proved?",
    sources: [build(4), suggestion, refund],
  },
] as const;

export function traceFor(index: number) {
  const { id, sources } = observations[index];
  return { offline: "#" + id, dashboard: "/challenge#" + id, sources };
}
export function observationFor(view: string) {
  return observations.find(({ id }) => id === view);
}
