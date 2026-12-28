// Independent, integer-cent prediction. No database or saved observations here.
import { usd } from "../incident/model";

export const timings = {
  wait: "Wait and commit",
  rollback: "Roll back",
  stale: "Stale read",
  serial: "One at a time",
  deadlock: "Deadlock + retry",
} as const;
export type Timing = keyof typeof timings;
export const amounts = { Wallet: 6000, Portal: 5000 };
export type Sender = keyof typeof amounts;
export const other = (name: Sender): Sender =>
  name === "Wallet" ? "Portal" : "Wallet";
export type Refund = {
  schedule: Exclude<Timing, "deadlock">;
  first: Sender;
  policy: "candidate" | "guarded";
};
export type Plan = Refund | { schedule: "deadlock" };

type Row = [
  order: number,
  channel: Sender,
  requested: number,
  opening: number,
  posted: number,
  balance: number,
];
type Snapshot = { remaining: number; journal: Row[] };
type Balances = Record<Sender, number>;
type Leg = [sender: Sender, account: Sender, attempt: number, delta: number];
type Accounts = { balances: Balances; legs: Leg[] };
export type RefundReceipt = Refund & {
  format: string;
  opening: number[];
  held: number;
  blockedBy: Sender | null;
  during: Snapshot;
  released: Snapshot;
  final: Snapshot;
};
export type TransferReceipt = {
  format: string;
  schedule: "deadlock";
  opening: Accounts;
  held: Balances;
  during: Accounts;
  cycle: Sender[][];
  victim: Sender;
  sqlstate: string;
  survivor: Accounts;
  retry: Sender;
  final: Accounts;
};
export type Receipt = RefundReceipt | TransferReceipt;
export type Step = {
  title: string;
  detail: string;
  action: string;
  wallet: string;
  portal: string;
  visible: string;
  blocked?: Sender | "both";
};

function refund(plan: Refund) {
  const { schedule, first, policy } = plan;
  const second = other(first);
  const guard = policy === "guarded";
  const wait = schedule === "rollback" || schedule === "wait";
  const serial = schedule === "serial";
  const undo = schedule === "rollback";
  const cap = 10000,
    a = amounts[first],
    b = amounts[second];
  const held = cap - a;
  const released = undo ? cap : held;
  const read = serial ? released : cap;
  const posted = b <= (guard ? released : read) ? b : 0;
  const remaining = released - posted;
  const rows: Row[] = undo ? [] : [[1, first, a, cap, a, held]];
  const receipt: RefundReceipt = {
    ...plan,
    format: "ri-race-1",
    opening: [cap, read],
    held,
    blockedBy: wait ? first : null,
    during: { remaining: cap, journal: [] },
    released: { remaining: released, journal: rows },
    final: {
      remaining,
      journal: [...rows, [2, second, b, read, posted, remaining]],
    },
  };
  const steps: Step[] = [];
  let leader = "Ready",
    follower = "Ready",
    committed = cap;
  function add(
    title: string,
    detail: string,
    action: string,
    blocked?: Sender,
  ) {
    steps.push({
      title,
      detail,
      action,
      blocked,
      wallet: first === "Wallet" ? leader : follower,
      portal: first === "Portal" ? leader : follower,
      visible: usd(committed) + " left",
    });
  }
  const statement =
    "UPDATE payment SET remaining = remaining - $1 WHERE id = 240" +
    (guard ? " AND remaining >= $1" : "") +
    " RETURNING remaining";
  const readAction = "SELECT remaining FROM payment WHERE id = 240";
  const readSecond = () => {
    follower = "Read " + usd(read);
    add(
      second + " reads " + usd(read),
      serial
        ? "The first transaction already committed. The new read sees the smaller balance."
        : "Both writers have now seen the full payment. Neither has posted a credit.",
      readAction,
    );
  };
  leader = "Read " + usd(cap);
  add(
    first + " reads the payment",
    first +
      " wants " +
      usd(a) +
      ". " +
      second +
      " wants " +
      usd(b) +
      ". Together these requests exceed the $100 payment.",
    readAction,
  );
  if (!serial) readSecond();
  leader = "Locked · " + usd(held) + " left";
  add(
    first + " locks the row",
    "Only " +
      first +
      " can see the deduction. A separate observer still sees the full $100 and an empty journal.",
    statement,
  );
  if (wait) {
    follower = "Waiting on " + first;
    add(
      second + " is blocked",
      second +
        " tries to update the same row. " +
        first +
        " must commit or roll back before this update can finish.",
      statement,
      second,
    );
  }
  committed = released;
  leader = undo ? "Rolled back" : "Posted " + usd(a);
  if (wait) follower = "Unblocked";
  add(
    first + (undo ? " rolls back" : " commits"),
    undo
      ? "The pending credit and its journal entry disappear together. " +
          second +
          " can use the entire payment."
      : serial
        ? "The next read will see the committed deduction."
        : second +
          " still holds the earlier $100 read. " +
          (wait ? "The lock is released." : "No update was waiting."),
    undo ? "ROLLBACK" : "COMMIT",
  );
  if (serial) readSecond();
  follower = posted ? "Staged " + usd(posted) : "Declined";
  add(
    second + (posted ? " stages a credit" : " declines the request"),
    posted && remaining < 0
      ? "The earlier $100 check permits the second deduction. The row now has a negative balance inside this transaction."
      : posted
        ? "After rollback the entire request fits. The second writer prepares a single credit."
        : guard
          ? "The update checks the committed balance. The request no longer fits, so zero rows change."
          : "A fresh read shows too little money for the request. The application declines it before any update.",
    guard || posted ? statement : "No UPDATE · record refusal",
  );
  committed = remaining;
  follower = posted ? "Posted " + usd(posted) : "Declined in full";
  add(
    second + " commits",
    remaining < 0
      ? "The payment is overdrawn by " +
          usd(-remaining) +
          ". " +
          (wait
            ? "The row lock only ordered the writes."
            : "Both writers made decisions before the first commit, even without a wait.")
      : undo
        ? "Only the second credit is visible. The rolled-back request left no journal entry."
        : "The second attempt is recorded with a zero credit. No past credit was reversed.",
    "COMMIT",
  );
  return { steps, receipt };
}

function transfer(victim: Sender) {
  const survivor = other(victim);
  const opening: Accounts = {
    balances: { Wallet: 10000, Portal: 10000 },
    legs: [],
  };
  function post(snapshot: Accounts, sender: Sender, attempt: number): Accounts {
    const balances = { ...snapshot.balances },
      recipient = other(sender),
      amount = amounts[sender];
    balances[sender] -= amount;
    balances[recipient] += amount;
    return {
      balances,
      legs: [
        ...snapshot.legs,
        [sender, sender, attempt, -amount],
        [sender, recipient, attempt, amount],
      ],
    };
  }
  const settled = post(opening, survivor, 1);
  const final = post(settled, victim, 2);
  const receipt: TransferReceipt = {
    format: "ri-race-1",
    schedule: "deadlock",
    opening,
    held: { Wallet: 4000, Portal: 5000 },
    during: opening,
    cycle: [
      ["Wallet", "Portal"],
      ["Portal", "Wallet"],
    ],
    victim,
    sqlstate: "40P01",
    survivor: settled,
    retry: victim,
    final,
  };
  const steps: Step[] = [
    {
      title: "Wallet locks its account",
      detail:
        "Two separate accounts start at $100 each. Wallet sends $60 to Portal. The debit stays private until both legs commit.",
      action: "Debit Wallet · $60.00",
      wallet: "Locked · $40.00 left",
      portal: "Ready",
      visible: "$200.00 total",
    },
    {
      title: "Portal locks its account",
      detail:
        "Portal is sending $50 the other way. Each writer has locked a different account.",
      action: "Debit Portal · $50.00",
      wallet: "Locked · $40.00 left",
      portal: "Locked · $50.00 left",
      visible: "$200.00 total",
    },
    {
      title: "Wallet needs Portal’s row",
      detail:
        "Wallet tries to credit the account held by Portal. Its debit is still uncommitted.",
      action: "Credit Portal · $60.00",
      wallet: "Waiting on Portal",
      portal: "Locked · $50.00 left",
      visible: "$200.00 total",
      blocked: "Wallet",
    },
    {
      title: "A circular wait",
      detail:
        "Portal now needs Wallet’s row. Neither transaction can finish. PostgreSQL will abort one. Either writer can be the victim.",
      action: "Credit Wallet · $50.00",
      wallet: "Waiting on Portal",
      portal: "Waiting on Wallet",
      visible: "$200.00 total",
      blocked: "both",
    },
    {
      title: "One transfer survives",
      detail:
        "With SQLSTATE 40P01, the victim loses its uncommitted debit. The surviving transfer commits both legs. The victim’s identity depends on the run.",
      action: "ROLLBACK victim · COMMIT survivor",
      wallet: "$40 or $150",
      portal: "$160 or $50",
      visible: "$200.00 total",
    },
    {
      title: "Retry the whole transfer",
      detail:
        "The victim starts a fresh transaction and repeats both legs once. Each transfer posts exactly once. The same $200 remains across the accounts.",
      action: "BEGIN · debit · credit · COMMIT",
      wallet: "$90.00 balance",
      portal: "$110.00 balance",
      visible: "$200.00 total",
    },
  ];
  return { steps, receipt };
}

export function predict(plan: Plan, victim: Sender = "Wallet") {
  return plan.schedule === "deadlock" ? transfer(victim) : refund(plan);
}

function same(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (
    !a ||
    !b ||
    typeof a !== "object" ||
    typeof b !== "object" ||
    Array.isArray(a) !== Array.isArray(b)
  )
    return false;
  const keys = Object.keys(a);
  return (
    keys.length === Object.keys(b).length &&
    keys.every(
      (key) =>
        Object.hasOwn(b, key) && same(Reflect.get(a, key), Reflect.get(b, key)),
    )
  );
}

export function checked(plan: Plan, raw: unknown): Receipt {
  const victim =
    plan.schedule === "deadlock" &&
    raw &&
    typeof raw === "object" &&
    "victim" in raw &&
    raw.victim === "Portal"
      ? "Portal"
      : "Wallet";
  if (!same(predict(plan, victim).receipt, raw)) throw Error("incomplete");
  return raw as Receipt;
}
