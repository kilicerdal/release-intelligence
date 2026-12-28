"""Compact current-review projections. Detail and decisions always read the full evidence."""

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from intelligence import MAX_AGE_HOURS


def summarize(run):
    meta = run.get("github", run.get("custom", {}))
    return {
        "variant": run.get("variant"),
        "title": meta.get("title", "Retry settlement after timeout"),
        "status": run["status"],
        "valid": run["valid"],
        "head": meta.get("head", run["revision"]),
        "base": meta.get("base_sha", run.get("base")),
        "tested": meta.get("tested", run["revision"]),
        "workflow": meta.get("run"),
        "collector": meta.get("collector", run.get("collector", "local")),
        "critical": [
            r["key"]
            for r in run["rows"]
            if r["severity"] == "Critical" and not r["covered"]
        ],
        "passed": sum(t["status"] == "passed" for t in run["tests"]),
        "total": len(run["tests"]),
        "policy": run["policy"],
        "telemetry": run.get("telemetry"),
        "ingest": run.get("ingest_ms"),
        "issues": run["issues"],
        "provenance": run.get("provenance"),
    }


def index_run(db, run_id, data):
    """Write last in the ingestion transaction, after all evidence files are present."""
    if data.get("probe"):
        return
    summary = summarize({**data, **data["initial"]})
    db.execute(
        """INSERT INTO review_cards
           (analysis, scope, sequence_no, attempt, created, ended, runtime, details)
           SELECT id, scope, sequence_no, attempt, created, %s, %s, %s
           FROM review_runs WHERE id=%s""",
        (data.get("ended"), data["runtime"], Jsonb(summary), run_id),
    )


def current_java_suite():
    from assurance.junit import current_suite

    try:
        return current_suite()
    except OSError:
        return None


# Restrict scopes before joining decision history. The materialized sets contain
# only compact index rows. Full contexts and rationales are fetched for the page.
QUEUE = """
WITH visible AS MATERIALIZED (
    SELECT *, (scope->>0='recovery' AND scope->>3 ~ '^(9[0-9]{3}|[1-9][0-9]{4,})$') AS practice
    FROM review_cards WHERE %(projects)s::text[] IS NULL OR scope->>0=ANY(%(projects)s::text[])
), heads AS (
    SELECT DISTINCT ON (scope) * FROM visible
    WHERE practice=%(practice)s
    ORDER BY scope,sequence_no DESC,attempt DESC,analysis DESC
), actions AS (
    SELECT DISTINCT ON (c.scope) c.scope,d.id,d.analysis,d.outcome,d.reviewer,
           d.context->>'owner' AS owner,d.context->>'due' AS due
    FROM visible c JOIN decisions d ON d.analysis=c.analysis
    ORDER BY c.scope,c.sequence_no DESC,c.attempt DESC,c.analysis DESC,d.id DESC
), candidates AS (
    SELECT h.*, a.id AS action, a.analysis=h.analysis AS decided, a.outcome,
           jsonb_array_length(h.details->'critical')>0 AS critical,
           CASE
             WHEN h.invalidated THEN 'Stored evidence changed or retired. Collect fresh evidence.'
             WHEN h.runtime IS NULL THEN 'Legacy snapshot · Recollect evidence under the current policy.'
             WHEN h.runtime IS DISTINCT FROM %(runtime)s THEN 'Local inputs changed. Collect a fresh suite.'
             WHEN h.details#>>'{provenance,suite_revision}' IS NOT NULL AND
                  h.details#>>'{provenance,suite_revision}' IS DISTINCT FROM %(java)s
               THEN 'Java suite changed. Collect fresh evidence.'
             WHEN h.ended < now()-make_interval(hours=>%(hours)s) OR h.ended > now()+interval '5 minutes'
               THEN 'Collection time falls outside the seven-day review window.'
             WHEN t.repo IS NOT NULL AND
                   (NOT t.active OR t.head<>h.details->>'head' OR t.base IS DISTINCT FROM h.details->>'base')
               THEN 'PR changed since collection. Import the current workflow.'
           END AS problem
    FROM heads h LEFT JOIN actions a USING(scope)
    LEFT JOIN review_targets t ON h.scope->>1='github' AND t.repo=h.scope->>2 AND t.number::text=h.scope->>3
    WHERE strpos(lower(concat_ws(' ',h.details->>'title',h.scope->>0,h.scope->>2,
                 '#' || (h.scope->>3),a.owner,a.due,a.reviewer)),lower(%(term)s)) > 0
), scored AS (
    SELECT *, (problem IS NULL AND (details->>'valid')::boolean) AS valid FROM candidates
), matches AS MATERIALIZED (
    SELECT * FROM scored
    WHERE CASE %(filter)s
       WHEN 'Critical' THEN critical
       WHEN 'On hold' THEN decided AND outcome='Hold'
       WHEN 'Pending' THEN decided IS NOT TRUE
       WHEN 'Stale or incomplete' THEN NOT valid
       ELSE true END
), page AS (
    SELECT * FROM matches ORDER BY valid,critical DESC,analysis DESC
    LIMIT %(size)s OFFSET %(offset)s
)
SELECT (SELECT count(*) FROM matches) AS total,
       EXISTS(SELECT 1 FROM visible WHERE practice) AS practice_available,
       EXISTS(SELECT 1 FROM visible WHERE scope->>0='recovery') AS has_recovery,
       p.analysis,p.scope,p.created,p.attempt,p.details,p.problem,p.decided,to_jsonb(d) AS followup
FROM (SELECT 1) anchor LEFT JOIN page p ON true LEFT JOIN decisions d ON d.id=p.action
ORDER BY p.valid,p.critical DESC,p.analysis DESC
"""


def queue(db, actor, runtime, *, page, size, term, status, practice):
    """Return one stable page, plus totals even when the page is empty."""
    with db.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            QUEUE,
            {
                "projects": list(actor.projects)
                if actor.projects is not None
                else None,
                "practice": practice,
                "hours": MAX_AGE_HOURS,
                "runtime": runtime,
                "java": current_java_suite(),
                "term": term.strip(),
                "filter": status,
                "size": size,
                "offset": (page - 1) * size,
            },
        ).fetchall()
    items = []
    for row in rows:
        if row["analysis"] is None:
            continue
        entry = row["details"]
        if row["problem"]:
            entry.update(
                status="Insufficient evidence", valid=False, issues=[row["problem"]]
            )
        items.append(
            dict(
                entry,
                id=row["analysis"],
                scope=row["scope"],
                created=row["created"],
                attempt=row["attempt"],
                archived=False,
                history=[row["followup"]] if row["decided"] else [],
                followup=row["followup"],
            )
        )
    return {
        "items": items,
        "total": rows[0]["total"],
        "page": page,
        "size": size,
        "practice_available": rows[0]["practice_available"],
        "can_practice": actor.review and rows[0]["has_recovery"],
    }
