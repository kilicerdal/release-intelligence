const cap = 10000;
export const wallet = 6000;
export const portal = [5000, 4000, 4001];
export const examples = ["Overpayment", "Valid split", "One cent over"];
export const leaders = ["Wallet", "Portal"];
type Attempt = {
  channel: string;
  requested: number;
  opening: number;
  posted: number;
  balance: number;
};
export type Trial = {
  policy: "candidate" | "guarded";
  waitObserved: boolean;
  secondUpdateMicros: number;
  attempts: Attempt[];
  total: number;
  remaining: number;
  expected: number[];
};
export type Report = {
  format: string;
  limit: number;
  sessions: number;
  isolation: string;
  trials: Trial[];
};

// Check the complete ordered matrix and independently reconstruct its ledger.
// A successful request alone is insufficient to display or export a trial.
export function verifyTrials(data: Report) {
  if (
    data?.format !== "ri-refund-race-1" ||
    Object.keys(data).length !== 5 ||
    data.limit !== cap ||
    data.sessions !== 2 ||
    data.isolation !== "READ COMMITTED" ||
    !Array.isArray(data.trials) ||
    data.trials.length !== 12
  )
    return false;
  return data.trials.every((row, index) => {
    const mode = index % 2,
      lead = Math.floor(index / 2) % 2;
    const pair = [wallet, portal[Math.floor(index / 4)]];
    const expected =
      pair[0] + pair[1] > cap ? [pair[lead]] : [pair[lead], pair[1 - lead]];
    if (
      !row ||
      Object.keys(row).length !== 7 ||
      row.policy !== (mode ? "guarded" : "candidate") ||
      row.waitObserved !== true ||
      !Number.isSafeInteger(row.secondUpdateMicros) ||
      row.secondUpdateMicros < 0 ||
      !Array.isArray(row.attempts) ||
      row.attempts.length !== 2 ||
      JSON.stringify(row.expected) !== JSON.stringify(expected)
    )
      return false;
    let balance = cap;
    for (let i = 0; i < 2; i++) {
      const r = row.attempts[i],
        k = (i + lead) % 2,
        amount = pair[k];
      const posted = mode ? (expected[i] ?? 0) : amount;
      balance -= posted;
      if (
        !r ||
        Object.keys(r).length !== 5 ||
        r.channel !== leaders[k] ||
        r.requested !== amount ||
        r.opening !== cap ||
        r.posted !== posted ||
        r.balance !== balance
      )
        return false;
    }
    return row.total === cap - balance && row.remaining === balance;
  });
}
