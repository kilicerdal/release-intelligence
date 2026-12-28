import { useState } from "react";
import { ArrowRight, ToggleLeft, ToggleRight, GitMerge } from "lucide-react";
import { css, report, Intro, Fact, money, Options, Status } from "./shared";

const { database, flags, builds } = report;

function Flag({
  name,
  on,
  toggle,
}: {
  name: string;
  on: boolean;
  toggle: () => void;
}) {
  return (
    <button className={css.flag} aria-pressed={on} onClick={toggle}>
      {on ? <ToggleRight aria-hidden /> : <ToggleLeft aria-hidden />}
      {name}
    </button>
  );
}

export function Rollout() {
  const [retry, send] = useState(true);
  const [scoped, scope] = useState(true);
  const [mode, run] = useState<"timeout" | "clean" | "repair">("timeout");
  const [reader, choose] = useState(2);
  const row = flags.find((r) => r.retry === retry && r.scoped === scoped)!;
  const result = row[mode];
  const selected = builds.filter(
    (r) => r.retry === retry && r.scoped === scoped,
  );
  const receipt = database.formats[reader];
  return (
    <>
      <div className={css.split}>
        <section className={css.panel}>
          <Intro
            kicker="Release gate · PR 201 × PR 202"
            title="Two changes pass alone. Together they fail."
          >
            PR 201 retries after a timeout. PR 202 gives each attempt its own
            key. Toggle both features to test the combined release.
          </Intro>
          <div className={css.pair} role="group" aria-label="Feature flags">
            <Flag
              name="Automatic retry"
              on={retry}
              toggle={() => send(!retry)}
            />
            <Flag
              name="Key per attempt"
              on={scoped}
              toggle={() => scope(!scoped)}
            />
          </div>
          <Options
            label="Delivery"
            current={mode}
            onChange={run}
            options={[
              ["timeout", "Lost reply"],
              ["clean", "Clean reply"],
              ["repair", "Stable key fix"],
            ]}
          />
          <div role="status">
            <div className={css.attempts}>
              {result.trace.map((item) => (
                <div key={item.attempt}>
                  <span>Attempt {item.attempt}</span>
                  <code>{item.token}</code>
                  <b>{item.result}</b>
                </div>
              ))}
            </div>
            <Status passed={result.passed}>
              {result.passed ? "One debit" : "Duplicate debit"} ·{" "}
              {money(result.balance)} available
            </Status>
            <p>
              {!result.passed
                ? "The new key bypasses the previous receipt. The release should be held."
                : mode === "clean"
                  ? "The first reply arrives. This path alone misses the failure."
                  : !retry
                    ? "The client checks status after the lost reply without submitting another debit."
                    : "Both deliveries share the transfer ID. The second returns the original result."}
            </p>
          </div>
        </section>
        <section className={css.panel}>
          <small>Isolated builds · Lost reply</small>
          <h3 className={css.question}>Would each build ship?</h3>
          <p>
            The same two feature switches apply to each build. Only the code
            present in that build can run.
          </p>
          <div className={css.sequence}>
            {selected.map((r) => (
              <div className={css.between} key={r.build}>
                <b>{r.build}</b>
                <Status passed={r.observation.passed}>
                  {r.observation.passed ? "Pass" : "Hold"}
                </Status>
              </div>
            ))}
          </div>
          <p className={css.note}>
            {builds.length} build and flag combinations tested. This comparison
            always uses the original builds with a lost reply.
          </p>
        </section>
      </div>
      <div className={css.columns}>
        <section className={css.panel}>
          <Intro
            kicker="Mixed versions · PostgreSQL"
            title="Where did the retry land?"
          >
            Two service processes share one account. Version 1 uses the transfer
            ID. Version 2 adds an attempt number.
          </Intro>
          <div className={css.routes}>
            {database.mixed.map((r) => (
              <div key={r.first + r.second}>
                <b>
                  {r.first} <ArrowRight aria-label="then" /> {r.second}
                </b>
                <code>{r.tokens.join(" + ")}</code>
                <Status passed={r.passed}>
                  {r.passed ? "Safe" : "Double"}
                </Status>
              </div>
            ))}
          </div>
        </section>
        <section className={css.panel}>
          <Intro
            kicker="Rollback rehearsal · PostgreSQL"
            title="Can the old reader recover?"
          >
            A new writer persists each receipt format. After reconnecting, both
            readers must recover exactly $25.
          </Intro>
          <div className={css.options} role="group" aria-label="Receipt format">
            {database.formats.map((row, index) => (
              <button
                key={row.format}
                onClick={() => choose(index)}
                aria-pressed={index === reader}
              >
                {row.format === "dual"
                  ? "Dual write"
                  : row.format === "legacy"
                    ? "Legacy"
                    : "Nested"}
              </button>
            ))}
          </div>
          <div role="status">
            <code className={css.record}>{JSON.stringify(receipt.record)}</code>
            <div className={css.pair}>
              <Fact label="Forward · v2">
                <Status passed={receipt.forward}>
                  {receipt.forward ? "Pass" : "Blocked"}
                </Status>
              </Fact>
              <Fact label="Rollback · v1">
                <Status passed={receipt.rollback}>
                  {receipt.rollback ? "Pass" : "Blocked"}
                </Status>
              </Fact>
            </div>
            <p>
              {receipt.rollback
                ? "The old reader can still recover cents. Keep dual writes until the rollback window closes."
                : "The previous version cannot find cents in the nested receipt. Restore the legacy field before rollout."}
            </p>
          </div>
          <a className={css.follow} href="#incident">
            <GitMerge aria-hidden />
            Investigate the incident
          </a>
        </section>
      </div>
    </>
  );
}
