"""Local account setup and explicit, opt-in evidence retention."""

import argparse

from access import provision
from analysis_engine import connect


def expire(db, days, apply=False):
    if days < 1:
        raise ValueError("Retention must be at least 1 day")
    db.execute("LOCK TABLE analyses,decisions IN SHARE ROW EXCLUSIVE MODE")
    rows = db.execute(
        """SELECT id FROM review_runs a WHERE expired IS NULL
        AND created < now() - make_interval(days=>%s)
        AND NOT EXISTS(SELECT 1 FROM decisions d WHERE d.analysis=a.id)
        AND EXISTS(SELECT 1 FROM review_runs b WHERE b.scope=a.scope AND (b.sequence_no,b.attempt,b.id)>(a.sequence_no,a.attempt,a.id)
          AND NOT COALESCE((b.snapshot->>'probe')::boolean,false))
        AND NOT EXISTS(SELECT 1 FROM jobs j WHERE j.analysis=a.id AND j.state IN ('pending','running'))
        AND EXISTS(SELECT 1 FROM artifacts t WHERE t.analysis=a.id)
        ORDER BY id""",
        (days,),
    ).fetchall()
    ids = [r[0] for r in rows]
    if apply:
        db.execute("DELETE FROM diagnostics WHERE analysis=ANY(%s)", (ids,))
        db.execute("DELETE FROM artifacts WHERE analysis=ANY(%s)", (ids,))
        db.execute("DELETE FROM recommendations WHERE analysis=ANY(%s)", (ids,))
        db.execute(
            """UPDATE analyses SET expired=now(),snapshot=(snapshot-'initial'-'diff') ||
            jsonb_build_object('diff','[]'::jsonb,'tests','[]'::jsonb,'complete',false,'artifacts','[]'::jsonb)
            WHERE id=ANY(%s)""",
            (ids,),
        )
    return ids


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    commands = cli.add_subparsers(dest="operation", required=True)
    user = commands.add_parser("user")
    user.add_argument("name")
    user.add_argument("role", choices=["reader", "reviewer"])
    user.add_argument("projects", nargs="+")
    retention = commands.add_parser("retention")
    retention.add_argument("days", type=int)
    retention.add_argument("--apply", action="store_true")
    args = cli.parse_args()
    if args.operation == "user":
        print(provision(args.name, args.projects, args.role))
    else:
        with connect() as db:
            print(
                "Retired" if args.apply else "Preview",
                expire(db, args.days, args.apply),
            )
