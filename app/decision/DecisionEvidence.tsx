import git from "../../evaluation/v10/history/report.json";
import { candidate, trace, count, usd } from "../incident/model";
const [wallet, portal, merged] = git.merge.branches.slice(1);
const guard = git.merge.flags.find((row) => row.a && row.b)!.guarded;
const amount = merged.actual;
const excess = amount - trace.original;
export function dollars(amount: number) {
  return amount % 100 === 0 ? usd(amount).slice(0, -3) : usd(amount);
}
export function credits(values: number[]) {
  return values.map(dollars).join(" + ");
}
export function Receipt({ guarded = false }: { guarded?: boolean }) {
  const value = guarded ? guard.actual : amount;
  const receipts = guarded ? guard.receipts : merged.receipts;
  return (
    <div className="dc-receipt">
      <div className="dc-row">
        <span className="dc-kicker">Order {trace.id}</span>
        <span>
          Payment limit <b>{dollars(trace.original)}</b>
        </span>
      </div>
      <div className="dc-credits">
        {receipts.map((r, i) => (
          <div key={r.channel}>
            <div className="dc-row">
              <span>
                {r.channel === "portal" ? "Portal" : "Wallet"} · HTTP {r.status}
              </span>
              <b>{dollars(r.credit)}</b>
            </div>
            <div className="dc-bar" aria-hidden="true">
              <i
                style={{
                  width: (r.credit / amount) * 100 + "%",
                  marginLeft:
                    (i ? (receipts[0].credit / amount) * 100 : 0) + "%",
                }}
              />
            </div>
          </div>
        ))}
      </div>
      <div className="dc-row dc-total">
        <span>Credits posted</span>
        <strong>{dollars(value)}</strong>
      </div>
      <div className="dc-row">
        <b className={guarded ? "dc-good" : "dc-bad"}>
          {guarded ? "Within the limit" : dollars(excess) + " over the limit"}
        </b>
        <span>{guarded ? "Repair" : "Candidate"}</span>
      </div>
    </div>
  );
}

export function Exposure({
  index,
  pick,
}: {
  index: number;
  pick: (i: number) => void;
}) {
  const wave = candidate.waves[index];
  const affected = wave.cohorts[1];
  return (
    <div className="dc-card">
      <span className="dc-kicker">Recorded rollout · Synthetic orders</span>
      <h2>How much would rollback leave behind?</h2>
      <div className="dc-scale" role="group" aria-label="Exposure level">
        {candidate.waves.map((r, i) => (
          <button
            key={r.percent}
            aria-pressed={index === i}
            onClick={() => pick(i)}
          >
            {r.percent}%
          </button>
        ))}
      </div>
      <div className="dc-numbers" aria-live="polite">
        {[
          ["Orders exposed", count(wave.exposed)],
          ["Orders affected", wave.differences],
          ["Excess credit", usd(wave.delta)],
        ].map(([name, n]) => (
          <div key={name}>
            <span>{name}</span>
            <b>{n}</b>
          </div>
        ))}
      </div>
      <p>
        {affected.exposed
          ? affected.divergent +
            " of " +
            affected.exposed +
            " concurrent orders broke the rule. Rollback prevents future errors. Posted credits still need reconciliation."
          : "This sample contains no concurrent orders. The first affected order appears at the 5% checkpoint."}
      </p>
      <details>
        <summary>Inspect the affected orders</summary>
        {candidate.incidents
          .filter((order) => order.id <= wave.exposed)
          .map((r) => (
            <div className="dc-line" key={r.id}>
              <span>Order {r.id}</span>
              <b>{credits(r.postings)}</b>
              <span>+{usd(r.centDelta)}</span>
            </div>
          ))}
        {!wave.differences && <p>No differences in this sample.</p>}
      </details>
    </div>
  );
}

export { wallet, portal, merged, amount, excess };
