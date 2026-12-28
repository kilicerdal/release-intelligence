"use client";
import { useState } from "react";
type Payment = { id: string; amount: number; state: string; attempts: number };
type Account = {
  balance: number;
  id: string;
  transfers: Record<string, Payment>;
};
import { usd, Top, usePageTitle } from "../release";
export default function Portal() {
  return (
    <>
      <Top queue />
      <AccountPortal />
    </>
  );
}
function AccountPortal() {
  usePageTitle("Account portal");
  const [fixed, toggle] = useState(false);
  const [a, set] = useState<Account>(),
    [busy, wait] = useState(false),
    [msg, say] = useState("");
  async function run(path = "", amount?: number) {
    wait(true);
    say("");
    try {
      const url =
        (fixed ? "/api/repaired/accounts" : "/api/bank/accounts") +
        (path ? "/" + a!.id : "");
      const r = await fetch(url + path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: amount ? JSON.stringify({ amount }) : undefined,
      });
      const body = await r.json().catch(() => null);
      if (!r.ok) {
        say(
          typeof body?.detail === "string"
            ? body.detail
            : r.status === 422
              ? "Enter a valid payment in dollars and cents."
              : "Unable to open the account. Check the sandbox and try again.",
        );
        // A timeout may follow a committed payment. Always check its balance.
        if (!path) return;
      }
      if (!path && typeof body?.id !== "string") throw Error();
      const accountUrl = path ? url : url + "/" + body.id;
      const snapshot = await fetch(accountUrl, { cache: "no-store" });
      if (!snapshot.ok) throw Error();
      set(await snapshot.json());
    } catch {
      say(
        path
          ? "Unable to confirm the latest balance. Check the sandbox before retrying."
          : "Sandbox unavailable. Check the local API, then open an account again.",
      );
    } finally {
      wait(false);
    }
  }
  return (
    <main className="portal">
      <section>
        <small>NORTHSTAR / FICTIONAL ACCOUNT</small>
        <h1>{a ? usd(a.balance) : "Transaction sandbox"}</h1>
        {!a && (
          <p>Open a practice account to test payments, timeouts and retries.</p>
        )}
        <label>
          Settlement version
          <select
            disabled={busy}
            value={fixed ? "fixed" : "original"}
            onChange={(e) => {
              toggle(e.target.value === "fixed");
              set(undefined);
              say("");
            }}
          >
            <option value="original">Original candidate</option>
            <option value="fixed">Repaired candidate</option>
          </select>
        </label>
        <button
          className={a ? "outlineBtn" : undefined}
          disabled={busy}
          onClick={() => run()}
        >
          {a ? "Start fresh" : "Open account"}
        </button>
        {msg && <p role="status">{msg}</p>}
        {a && (
          <>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                run(
                  "/payments",
                  Math.round(
                    Number(new FormData(e.currentTarget).get("usd")) * 100,
                  ),
                );
              }}
            >
              <label>
                Payment (USD)
                <input
                  name="usd"
                  type="number"
                  required
                  min=".01"
                  max="100000"
                  step=".01"
                  defaultValue="25"
                />
              </label>
              <button disabled={busy}>Create payment</button>
            </form>

            {Object.values(a.transfers).map((p) => (
              <article key={p.id}>
                <b>
                  {usd(p.amount)} · {p.state}
                </b>
                <p>
                  {p.attempts} {p.attempts === 1 ? "attempt" : "attempts"}
                </p>
                {p.state !== "settled" && (
                  <div className="flex flex-wrap gap-2">
                    <button
                      disabled={busy}
                      onClick={() => run("/payments/" + p.id + "/settle")}
                    >
                      {p.attempts ? "Retry" : "Settle"}
                    </button>
                    <button
                      className="outlineBtn"
                      disabled={busy}
                      onClick={() =>
                        run("/payments/" + p.id + "/settle?timeout=true")
                      }
                    >
                      Simulate timeout
                    </button>
                  </div>
                )}
              </article>
            ))}
          </>
        )}
      </section>
    </main>
  );
}
