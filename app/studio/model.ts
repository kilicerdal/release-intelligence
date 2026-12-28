// The offline model mirrors the three Python settlement providers. The
// parity suite checks every response and state transition against their code.
export const variants = ["original", "stable", "repaired"] as const;
export type Variant = (typeof variants)[number];
export const names: Record<Variant, string> = {
  original: "Candidate",
  stable: "Partial repair",
  repaired: "Full repair",
};
export const opening = 100000;
export const money = (cents: number) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(
    cents / 100,
  );
export function parseCents(value: string) {
  if (!/^\d{1,5}(?:\.\d{1,2})?$/.test(value)) return null;
  const [dollars, cents = ""] = value.split(".");
  const amount = Number(dollars) * 100 + Number(cents.padEnd(2, "0"));
  return amount >= 1 && amount <= 1000000 ? amount : null;
}
export type Scenario = { amount: number; lost: number; retry: boolean };
export const first: Scenario = { amount: 2500, lost: 1, retry: true };
export type EventState = {
  balance: number;
  debits: number;
  state: "pending" | "settled" | "unconfirmed";
  status: number;
  posted: boolean;
};
export function replay({ amount, lost, retry }: Scenario, variant: Variant) {
  if (
    !Number.isInteger(amount) ||
    amount < 1 ||
    amount > 1000000 ||
    !Number.isInteger(lost) ||
    lost < 0 ||
    lost > 3
  )
    throw new RangeError("Invalid scenario");
  let balance = opening,
    debits = 0;
  let state: EventState["state"] = "pending";
  const events: EventState[] = [
    { balance, debits, state, status: 0, posted: false },
  ];
  const attempts = retry ? lost + 1 : 1;
  for (let i = 0; i < attempts; i++) {
    const timeout = i < lost;
    const posted = variant === "original" || debits === 0;
    // The partial repair checks funds before recognizing an existing debit.
    if (amount > balance && (variant !== "repaired" || posted)) {
      events.push({ balance, debits, state, status: 409, posted: false });
      break;
    }
    if (posted) {
      balance -= amount;
      debits++;
    }
    state = timeout ? "unconfirmed" : "settled";
    events.push({
      balance,
      debits,
      state,
      status: timeout ? 504 : 200,
      posted,
    });
  }
  return events;
}
export function compare(scenario: Scenario) {
  const paths = variants.map((v) => replay(scenario, v));
  const length = Math.max(...paths.map((p) => p.length));
  return Array.from({ length }, (_, i) =>
    paths.map((p) => p[Math.min(i, p.length - 1)]),
  );
}
export function finding(trace: EventState[]) {
  const [candidate, partial, repair] = trace;
  const shortfall = repair.balance - candidate.balance;
  if (shortfall > 0)
    return {
      title: money(shortfall) + " missing",
      text:
        "The candidate created a new debit key on retry. One transfer triggered " +
        candidate.debits +
        " debits.",
      severity: "bad",
    };
  if (partial.status !== repair.status)
    return {
      title: "A valid retry was rejected",
      text: "Both earlier versions check available funds before recognizing the existing debit. The full repair confirms the original payment.",
      severity: "bad",
    };
  if (repair.status === 409)
    return {
      title: "Insufficient funds",
      text: "The payment exceeds the opening balance. All three versions reject it before posting a debit.",
      severity: "ok",
    };
  if (repair.status === 504)
    return {
      title: "Confirmation missing",
      text: "Money has moved. Without another request, the caller cannot confirm settlement.",
      severity: "warning",
    };
  if (!repair.status)
    return {
      title: "Ready to send",
      text: "All three accounts start with the same balance. Step through the first request to compare outcomes.",
      severity: "plain",
    };
  return {
    title: "These attempts agree",
    text: "This sequence settled once in all versions. Try losing a confirmation to exercise the retry path.",
    severity: "ok",
  };
}
export type Decision = "Approve release" | "Investigate first";
export type Review =
  "Hold for repair" | "Request more evidence" | "Approve with exception";
export const choices = [
  "Hold for repair",
  "Request more evidence",
  "Approve with exception",
] as const;
export const recommendations: Record<Review, string> = {
  "Hold for repair":
    "Require one posting per transfer and a passing retry at the balance boundary before accepting a repair.",
  "Request more evidence":
    "Collect balance, debit identity and settlement state after a lost response and the next request.",
  "Approve with exception":
    "This accepts an open retry risk in the exercise. Record an owner, impact and follow-up before any real release.",
};
