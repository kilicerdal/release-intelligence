import { useState } from "react";
import {
  Check,
  Clock3,
  Download,
  History,
  RotateCw,
  UserRound,
} from "lucide-react";
import { request } from "../release";
import { EvidencePanel } from "./Evidence";
import { download, readFile, type Busy, type Ticket } from "./types";
import s from "./intake.module.css";

function time(iso: string) {
  return new Date(iso)
    .toISOString()
    .replace("T", " ")
    .replace(/\.\d+Z/, " UTC");
}
function Action({
  ticket,
  run,
  show,
}: {
  ticket: Ticket;
  run: Busy;
  show: (t: Ticket) => void;
}) {
  const { roles, evidence } = ticket;
  const deps = evidence.policy.dependencies;
  const pending = deps.filter(
    (d) => !ticket.upstream[d]?.available || ticket.upstream[d]?.stale,
  );
  const uncovered = evidence.risks.filter(
    (k) =>
      !ticket.risks[k] ||
      Date.parse(ticket.risks[k].until!) <= Date.parse(ticket.at),
  );
  const types = [
    ...(deps.length && roles.includes("Engineering") ? ["Dependency"] : []),
    ...(evidence.risks.length && roles.includes("QA") ? ["Risk"] : []),
    "Approve",
    "Hold",
    ...(!evidence.github ? ["Evidence"] : []),
  ];
  const first =
    pending.length && types.includes("Dependency")
      ? "Dependency"
      : uncovered.length && types.includes("Risk")
        ? "Risk"
        : evidence.hard.length && !evidence.github
          ? "Evidence"
          : "Approve";
  const [kind, choose] = useState(first);
  const [role, asRole] = useState(
    roles.find((r) => !ticket.approvals[r]) || roles[0],
  );
  const [reviewer, identify] = useState(ticket.user || "");
  const [reason, explain] = useState("");
  const [dependency, dep] = useState(pending[0] || deps[0]);
  const [source, link] = useState("");
  const pinned = ticket.upstream[dependency]?.reference;
  const [available, mark] = useState("true");
  const [subject, select] = useState(uncovered[0] || evidence.risks[0]);
  const [owner, assign] = useState("");
  const [hours, expire] = useState("12");
  const [report, attach] = useState<File>();
  const selected =
    kind === "Dependency" ? "Engineering" : kind === "Risk" ? "QA" : role;
  const canApprove = !ticket.blocks.length && !ticket.approvals[selected];
  const labels: Record<string, string> = {
    Dependency: "Record upstream status",
    Risk: "Accept a skipped advisory check",
    Approve: "Approve this revision",
    Hold: "Put the review on hold",
    Evidence: "Replace the JUnit report",
  };
  if (!roles.length)
    return (
      <p className={s.copy}>
        This account can inspect the journal. Ask a provisioned reviewer to
        record a decision.
      </p>
    );
  return (
    <section className={s.panel}>
      <p className={s.kicker}>
        {ticket.user ? "Authenticated review" : "Local role simulation"}
      </p>
      <h2>Record a decision</h2>
      <p className={s.copy}>
        {ticket.user
          ? "Your account determines your available roles."
          : "Use separate aliases for QA and engineering. Local aliases are self-declared."}{" "}
        Each evidence, dependency or risk change resets both approvals.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            const extra =
              kind === "Dependency"
                ? {
                    subject: dependency,
                    available: available === "true",
                    reference: pinned || source.trim() || undefined,
                  }
                : kind === "Risk"
                  ? { subject, owner, hours: Number(hours) }
                  : kind === "Evidence" && report
                    ? { report: await readFile(report, 256000) }
                    : {};
            show(
              await request<Ticket>("intake/" + ticket.id, {
                kind,
                previous: ticket.position,
                role: selected,
                reviewer,
                reason,
                ...extra,
              }),
            );
          });
        }}
      >
        <label>
          Action
          <select value={kind} onChange={(e) => choose(e.target.value)}>
            {types.map((t) => (
              <option value={t} key={t}>
                {labels[t]}
              </option>
            ))}
          </select>
        </label>
        {kind === "Dependency" && (
          <div className={s.fields}>
            <label>
              Upstream version
              <select
                value={dependency}
                onChange={(e) => {
                  dep(e.target.value);
                  link("");
                }}
              >
                {deps.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            </label>
            <label>
              Attested status
              <select value={available} onChange={(e) => mark(e.target.value)}>
                <option value="true">Available</option>
                <option value="false">Blocked</option>
              </select>
            </label>
          </div>
        )}
        {kind === "Dependency" && (
          <label>
            Linked review ID
            <input
              value={pinned || source}
              readOnly={!!pinned}
              onChange={(e) => link(e.target.value)}
              placeholder="Optional for manual attestations"
            />
            <span className={s.hint}>
              Link a standalone review for the same owner and exact version. A
              linked hold or expiry blocks this release on the next read. Each
              link is permanent for this review.
            </span>
          </label>
        )}
        {kind === "Risk" && (
          <>
            <label>
              Advisory requirement
              <select value={subject} onChange={(e) => select(e.target.value)}>
                {evidence.risks.map((key) => (
                  <option key={key}>{key}</option>
                ))}
              </select>
            </label>
            <div className={s.fields}>
              <label>
                Follow-up owner
                <input
                  required
                  minLength={2}
                  maxLength={40}
                  value={owner}
                  onChange={(e) => assign(e.target.value)}
                />
              </label>
              <label>
                Valid for 1–72 hours
                <input
                  required
                  type="number"
                  min={1}
                  max={72}
                  value={hours}
                  onChange={(e) => expire(e.target.value)}
                />
              </label>
            </div>
          </>
        )}
        {kind === "Evidence" && (
          <label>
            New JUnit XML for this same revision
            <input
              type="file"
              accept=".xml,application/xml,text/xml"
              required
              onChange={(e) => attach(e.target.files?.[0])}
            />
          </label>
        )}
        <div className={s.fields}>
          <label>
            Review role
            <select
              value={selected}
              disabled={kind === "Dependency" || kind === "Risk"}
              onChange={(e) => asRole(e.target.value)}
            >
              {roles.map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
          </label>
          <label>
            Reviewer alias
            <input
              required
              readOnly={!!ticket.user}
              minLength={2}
              maxLength={40}
              value={reviewer}
              onChange={(e) => identify(e.target.value)}
            />
          </label>
        </div>
        <label>
          Reason and evidence reference
          <textarea
            required
            minLength={10}
            maxLength={200}
            rows={2}
            value={reason}
            placeholder="Describe what you verified in 10–200 characters."
            onChange={(e) => explain(e.target.value)}
          />
        </label>
        {kind === "Approve" && !canApprove && (
          <p className={s.notice}>
            Resolve any remaining blocks and select a role that has yet to
            approve.
          </p>
        )}
        <button disabled={kind === "Approve" && !canApprove}>
          <Check />
          Record {selected} action
        </button>
      </form>
    </section>
  );
}

export function Review({
  ticket,
  run,
  show,
}: {
  ticket: Ticket;
  run: Busy;
  show: (t: Ticket) => void;
}) {
  const { evidence } = ticket;
  function read(query = "") {
    run(async () => show(await request<Ticket>("intake/" + ticket.id + query)));
  }
  return (
    <div className={s.split}>
      <div className={s.stack}>
        <section className={s.panel}>
          <div className={s.heading}>
            <div>
              <p className={s.kicker}>
                {ticket.historical ? "Historical snapshot" : "Current review"} ·
                Event {ticket.position} of {ticket.latest}
              </p>
              <h2
                className={ticket.state === "Cleared" ? s.good : s.warn}
                aria-live="polite"
              >
                {ticket.state === "Waiting"
                  ? "Awaiting approval"
                  : ticket.state}
              </h2>
            </div>
            <button className={s.secondary} onClick={() => read()}>
              <RotateCw />
              {ticket.historical ? "Return to latest" : "Refresh"}
            </button>
          </div>
          <p className={s.copy}>
            As of {time(ticket.at)} ·{" "}
            {ticket.timeline[0].authenticated
              ? "Account-bound actions"
              : "Local simulation"}
          </p>
          <div className={s.people}>
            {["QA", "Engineering"].map((role) => (
              <div key={role}>
                <UserRound />
                <span>
                  {role}
                  <strong>
                    {ticket.approvals[role]?.reviewer ?? "Pending"}
                  </strong>
                </span>
              </div>
            ))}
          </div>
          {ticket.hold && (
            <p className={s.notice}>
              {ticket.hold.role} placed a hold. That role must approve to lift
              it.
            </p>
          )}
          {ticket.blocks.length > 0 && (
            <ul className={s.errors}>
              {ticket.blocks.map((block) => (
                <li key={block}>{block}</li>
              ))}
            </ul>
          )}
          {Object.entries(ticket.upstream).map(([key, item]) => (
            <p key={key} className={s.copy}>
              {key} ·{" "}
              {item.stale
                ? "Recheck required"
                : item.available
                  ? "Available"
                  : "Blocked"}{" "}
              · Confirmed by {item.reviewer}
              {item.reference && (
                <a href={"/intake?ticket=" + item.reference + "#review"}>
                  Open latest upstream review
                </a>
              )}
            </p>
          ))}
          {Object.entries(ticket.risks).map(([key, item]) => (
            <p key={key} className={s.copy}>
              {key} · {item.owner} ·{" "}
              {Date.parse(item.until!) <= Date.parse(ticket.at)
                ? "Expired"
                : "Expires"}{" "}
              {time(item.until!)}
            </p>
          ))}
          {ticket.state === "Cleared" && (
            <p className={s.notice}>
              Both approvals apply to this evidence as of the displayed time. No
              deployment or external approval was made.
            </p>
          )}
        </section>
        {!ticket.historical && (
          <Action key={ticket.position} ticket={ticket} run={run} show={show} />
        )}
        <EvidencePanel data={evidence} />
      </div>
      <aside className={s.stack}>
        <section className={s.panel}>
          <p className={s.kicker}>Private journal</p>
          <h2>
            <History />
            Review history
          </h2>
          <p className={s.copy}>
            Choose an event to see only the evidence and decisions known at that
            time. Bookmark this page to revisit the review.
          </p>
          <p className={s.hint}>
            Review ID <code>{ticket.id}</code>
          </p>
          <label>
            Event position
            <select
              value={ticket.historical ? ticket.position : "current"}
              onChange={(e) =>
                read(
                  e.target.value === "current"
                    ? ""
                    : "?position=" + e.target.value,
                )
              }
            >
              <option value="current">Latest</option>
              {Array.from({ length: ticket.latest }, (_, i) => (
                <option key={i + 1} value={i + 1}>
                  After event {i + 1}
                </option>
              ))}
            </select>
          </label>
          <details className={s.detail}>
            <summary>
              <Clock3 />
              Choose an exact time
            </summary>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const at = new FormData(e.currentTarget).get("instant");
                read("?at=" + encodeURIComponent(at + "Z"));
              }}
            >
              <label>
                As of, UTC
                <input type="datetime-local" step={1} name="instant" required />
              </label>
              <button className={s.secondary}>Reconstruct</button>
            </form>
          </details>
          <ol className={s.timeline}>
            {ticket.timeline
              .slice()
              .reverse()
              .map((item) => (
                <li key={item.position}>
                  <button
                    className={s.jump}
                    onClick={() => read("?position=" + item.position)}
                  >
                    {item.position}. {item.kind}
                    {item.subject ? " · " + item.subject : ""}
                    {item.kind === "Dependency"
                      ? item.available
                        ? " available"
                        : " blocked"
                      : ""}
                  </button>
                  <p>
                    {item.reviewer}
                    {item.role ? " · " + item.role : ""}
                  </p>
                  {item.reason && <p>{item.reason}</p>}
                  <time dateTime={item.at}>{time(item.at)}</time>
                </li>
              ))}
          </ol>
          <button
            className={s.secondary}
            onClick={() => download(ticket, "private-intake-review.json")}
          >
            <Download />
            Export private snapshot
          </button>
        </section>
      </aside>
    </div>
  );
}
