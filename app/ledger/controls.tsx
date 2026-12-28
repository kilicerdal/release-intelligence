import { useState } from "react";
import {
  ArrowRight,
  Database,
  ArrowDown,
  Clock3,
  CalendarCheck,
  TableProperties,
} from "lucide-react";
import { css, report, Fact, Intro, money, Options, Status } from "./shared";

const { database, statements, calendar, conversions } = report;

export function Durability() {
  const [scope, chooseScope] = useState<"protected" | "faulty">("protected");
  const [point, choosePoint] = useState<"before" | "after">("after");
  const race = database[scope],
    crash = database[point];
  const safe = race.tokens.length === 1;
  return (
    <>
      <div className={css.split}>
        <section className={css.panel}>
          <Intro
            kicker="Recorded on PostgreSQL"
            title="Four workers, one payment"
          >
            The test holds an account lock until PostgreSQL reports all four
            workers waiting. Releasing it lets them compete for the same $25
            transfer.
          </Intro>
          <Options
            label="Debit key"
            current={scope}
            onChange={chooseScope}
            options={[
              ["protected", "Stable key"],
              ["faulty", "New key per attempt"],
            ]}
          />
          <div role="status">
            <div className={css.facts}>
              <Fact label="Processes">{race.processes}</Fact>
              <Fact label="Connections">{race.connections}</Fact>
              <Fact label="Blocked">{race.waiting}</Fact>
            </div>
            <div className={css.race}>
              <div className={css.workers}>
                {race.results.map((_, index) => (
                  <span key={index}>P{index + 1}</span>
                ))}
              </div>
              <ArrowDown aria-hidden />
              <b>
                <Database aria-hidden /> Account row lock
              </b>
              <ArrowDown aria-hidden />
              <div className={css.tokens}>
                {race.tokens.map((token) => (
                  <code key={token}>{token}</code>
                ))}
              </div>
            </div>
            <Status passed={safe}>
              {safe
                ? "One debit, three safe replays"
                : "Four debits for one transfer"}
            </Status>
            <p>
              Balance after retrying <b>{money(race.balance)}</b>. The payment
              key
              {safe
                ? " stayed the same for every delivery."
                : " changed with each attempt."}
            </p>
          </div>
        </section>
        <section className={css.panel}>
          <Intro kicker="Worker exit" title="Did the debit survive?">
            The worker exits on either side of commit. A fresh connection checks
            committed rows before a new worker retries.
          </Intro>
          <Options
            label="Crash point"
            current={point}
            onChange={choosePoint}
            options={[
              ["before", "Before commit"],
              ["after", "After commit"],
            ]}
          />
          <div role="status">
            <div className={css.sequence}>
              <Fact label="Process exit">Code {crash.exit} · No reply</Fact>
              <Fact label="After reconnect">
                {money(crash.beforeRetry.balance)} ·{" "}
                {crash.beforeRetry.tokens.length === 1
                  ? "One debit"
                  : "No debit"}
              </Fact>
              <Fact label="Next worker">Retry {crash.retry}</Fact>
              <Fact label="Recovered balance">{money(crash.balance)}</Fact>
            </div>
            <Status passed={crash.tokens.length === 1}>
              One durable debit
            </Status>
          </div>
          <p className={css.note}>
            These drills reproduce an application crash. PostgreSQL stays
            running.
          </p>
        </section>
      </div>
      <section className={css.panel}>
        <h3>What happens when funds run out?</h3>
        <p>
          One separate account starts with $1,000. The full-balance retry must
          find the original receipt before checking available funds.
        </p>
        <div className={css.checks}>
          {[
            "Wrong currency",
            "Zero amount",
            "Full balance",
            "Changed amount",
            "Exact repeat",
            "New payment",
          ].map((name, n) => (
            <Fact key={name} label={name}>
              {database.controls.results[n]}
            </Fact>
          ))}
        </div>
      </section>
    </>
  );
}

export function Reconcile() {
  const [mode, choose] = useState<keyof typeof statements>("break");
  const sample = statements[mode];
  const totals = Object.entries(sample.book);
  const statement: Record<string, number> = sample.statement;
  return (
    <div className={css.split}>
      <section className={css.panel}>
        <Intro
          kicker="End of day · Separate statement fixture"
          title="Can equal totals hide a missing payment?"
        >
          Match independent ledger and statement rows by settlement date,
          transfer, currency and amount. Keep every repeated row.
        </Intro>
        <Options
          label="Statement sample"
          current={mode}
          onChange={choose}
          options={[
            ["break", "Faulty export"],
            ["reordered", "Reordered rows"],
            ["next", "Next day"],
          ]}
        />
        <table className={css.table}>
          <caption>{sample.day} · Amounts by currency</caption>
          <thead>
            <tr>
              <th scope="col">Currency</th>
              <th scope="col">Ledger</th>
              <th scope="col">Statement</th>
            </tr>
          </thead>
          <tbody>
            {totals.map(([currency, minor]) => (
              <tr key={currency}>
                <th scope="row">{currency}</th>
                <td>{money(minor, currency)}</td>
                <td>{money(statement[currency], currency)}</td>
              </tr>
            ))}
            <tr>
              <th scope="row">Rows</th>
              <td>{sample.rows}</td>
              <td>{sample.received}</td>
            </tr>
          </tbody>
        </table>
        <Status passed={sample.totalsMatch}>
          {sample.totalsMatch ? "Totals agree" : "Totals differ"}
        </Status>
      </section>
      <section className={css.panel}>
        <small>Transfer check</small>
        <div className={css.decision} role="status">
          <Status passed={sample.matched}>
            {sample.matched ? "All transfers match" : "Two discrepancies"}
          </Status>
          {sample.matched ? (
            <p>
              {mode === "next"
                ? "The next day has one transfer. Earlier discrepancies stay on the original settlement date."
                : "Changing the order of the statement leaves every transfer intact."}
            </p>
          ) : (
            <>
              <div className={css.sequence}>
                {[
                  ...sample.missing.map((i) => ({ ...i, kind: "Missing" })),
                  ...sample.extra.map((i) => ({ ...i, kind: "Extra copy" })),
                ].map((item) => (
                  <Fact key={item.transfer} label={item.kind}>
                    {item.transfer} · {money(item.minor, item.currency)}
                  </Fact>
                ))}
              </div>
              <p>
                The extra copy and the omission cancel each other in the dollar
                total. Both transfers need review before close.
              </p>
            </>
          )}
        </div>
        <a className={css.follow} href="#calendar">
          Check settlement dates <ArrowRight aria-hidden />
        </a>
      </section>
    </div>
  );
}

function Picker({
  label,
  rows,
  index,
  change,
}: {
  label: string;
  rows: { name: string }[];
  index: number;
  change: (index: number) => void;
}) {
  return (
    <label className={css.picker}>
      {label}
      <select value={index} onChange={(e) => change(Number(e.target.value))}>
        {rows.map((r, i) => (
          <option value={i} key={r.name}>
            {r.name}
          </option>
        ))}
      </select>
    </label>
  );
}

export function Calendar() {
  const [index, change] = useState(8);
  const row = calendar[index],
    missed = calendar.filter((item) => item.day !== item.fixed);
  return (
    <div className={css.split}>
      <section className={css.panel}>
        <Intro
          kicker="Settlement · America/New_York"
          title="Which day owns the payment?"
        >
          The fictional bank closes at 17:00 local time. A payment arriving
          exactly at close moves to the next open weekday.
        </Intro>
        <Picker
          label="Boundary case"
          rows={calendar}
          index={index}
          change={change}
        />
        <div role="status">
          <div className={css.pair}>
            <Fact label="UTC instant">{row.instant.replace("T", " ")}</Fact>
            <Fact label="New York time">{row.local.replace("T", " ")}</Fact>
          </div>
          <div className={css.pair}>
            <Fact label="Local calendar">{row.day}</Fact>
            <Fact label="Fixed 22:00 UTC">{row.fixed}</Fact>
          </div>
          <Status passed={row.day === row.fixed}>
            {row.day === row.fixed
              ? "Both rules agree"
              : "Fixed UTC assigns the wrong day"}
          </Status>
          <p>
            {row.day !== row.fixed
              ? "Daylight time moves the New York cutoff to 21:00 UTC. The fixed rule closes an hour late."
              : "The local offset and the next open day determine this settlement date."}
          </p>
        </div>
      </section>
      <section className={css.panel}>
        <small>Calendar controls</small>
        <h3 className={css.question}>{calendar.length} boundary cases</h3>
        <p>
          The fixed clock fails {missed.length}. Inspect each disagreement or
          compare the two occurrences of 01:30.
        </p>
        <div className={css.actions}>
          {calendar.map((item, i) =>
            item.day !== item.fixed || item.name.includes("01:30") ? (
              <button
                className={css.outline}
                key={item.name}
                aria-pressed={index === i}
                onClick={() => change(i)}
              >
                <Clock3 aria-hidden />
                {item.name}
              </button>
            ) : null,
          )}
        </div>
        <h3>
          <CalendarCheck aria-hidden />
          Sample closures
        </h3>
        <p>
          Weekends, 3 July and 25 December 2026, and 1 January 2027. This sample
          calendar is intentionally limited.
        </p>
      </section>
    </div>
  );
}

export function Currency() {
  const [index, change] = useState(0);
  const row = conversions[index];
  const invalid = row.expected === null;
  const scale = (code: string) =>
    report.precision[code as keyof typeof report.precision];
  return (
    <div className={css.split}>
      <section className={css.panel}>
        <Intro
          kicker="Payments · Currency precision"
          title="What should the receipt show?"
        >
          Use the original quote and round once to the destination currency. At
          an exact midpoint, choose the nearest even minor unit.
        </Intro>
        <Picker
          label="Conversion case"
          rows={conversions}
          index={index}
          change={change}
        />
        <div role="status">
          <div className={css.pair}>
            <Fact label="Payment">
              {row.input} {row.source}
            </Fact>
            <Fact label="Locked rate">
              {row.rate} {row.target} / {row.source}
            </Fact>
          </div>
          <div className={css.pair}>
            <Fact label="Expected">
              {invalid ? "Reject input" : row.expected + " " + row.target}
            </Fact>
            <Fact label="Receipt">
              {row.receipt} {row.target}
            </Fact>
          </div>
          <Status passed={row.passed}>
            {row.passed
              ? "Receipt matches"
              : invalid
                ? "Source precision exceeded"
                : "Receipt mismatch"}
          </Status>
          <p>
            {invalid
              ? row.source +
                " accepts " +
                scale(row.source) +
                " decimal places. Reject the source amount before conversion."
              : row.name === "Quote drift"
                ? "The receipt used 151 instead of the original rate of 150. A retry must preserve the quote."
                : row.name === "Double rounding"
                  ? "150.501 rounds to 151. Rounding first to 150.50 creates a false midpoint."
                  : row.target +
                    " amounts use " +
                    scale(row.target) +
                    " decimal places."}
          </p>
        </div>
      </section>
      <section className={css.panel}>
        <small>Receipt review</small>
        <h3 className={css.question}>
          {conversions.filter((r) => !r.passed).length} of {conversions.length}{" "}
          need review
        </h3>
        <p>
          Amounts and rates use exact decimal arithmetic in the Python runner.
        </p>
        <div className={css.actions}>
          {conversions.map((item, n) => (
            <button
              key={item.name}
              className={css.outline}
              aria-pressed={index === n}
              onClick={() => change(n)}
            >
              {item.name}
              <Status passed={item.passed}>
                {item.passed ? "Match" : "Review"}
              </Status>
            </button>
          ))}
        </div>
        <h3>
          <TableProperties aria-hidden />
          Source precision
        </h3>
        <p>
          JPY uses whole yen, USD uses cents and KWD uses thousandths of a
          dinar.
        </p>
      </section>
    </div>
  );
}
