"""Rehearse committed schema changes and reverse migrations on labeled payments."""

from dataclasses import dataclass

import psycopg

INITIAL = """
create table payments (
    id text primary key,
    amount numeric(12,2) not null,
    currency text not null default 'USD',
    memo text
);
insert into payments values
    ('p1', 100.20, 'USD', 'First installment'),
    ('p2', 25.49, 'USD', 'Final installment'),
    ('p3', 10.00, 'EUR', NULL),
    ('p4', 12.50, 'EUR', 'Shared order');
create temporary table snapshot (like payments including all);
insert into snapshot select * from payments;
"""


@dataclass(frozen=True)
class Migration:
    name: str
    forward: str
    reverse: str


MIGRATIONS = (
    Migration(
        "Add an optional reference",
        "alter table payments add column reference text",
        "alter table payments drop column reference",
    ),
    Migration(
        "Remove fractional precision",
        "alter table payments alter column amount type numeric(12,0)",
        "alter table payments alter column amount type numeric(12,2)",
    ),
    Migration(
        "Change the default currency",
        "alter table payments alter column currency set default 'EUR'",
        "alter table payments alter column currency set default 'USD'",
    ),
    Migration(
        "Move one cent between customers",
        """update payments set amount=case when id='p1' then amount-0.01 when id='p2' then amount+0.01 else amount end""",
        """update payments set amount=case when id='p1' then amount+0.01 when id='p2' then amount-0.01 else amount end""",
    ),
    Migration(
        "Drop payment notes",
        "alter table payments drop column memo",
        "alter table payments add column memo text",
    ),
)


def inspect(db):
    columns = db.execute("""
        select a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,
               pg_get_expr(d.adbin,d.adrelid)
        from pg_attribute a left join pg_attrdef d on a.attrelid=d.adrelid and a.attnum=d.adnum
        where a.attrelid='payments'::regclass and a.attnum>0 and not a.attisdropped
        order by a.attnum
    """).fetchall()
    schema = {
        name: {"type": kind, "required": required, "default": default}
        for name, kind, required, default in columns
    }
    cursor = db.execute("select * from payments order by id")
    data = {}
    for item in cursor.fetchall():
        row = dict(zip(schema, item, strict=True))
        amount = row.pop("amount") * 100
        if int(amount) != amount:
            raise ValueError("Sub-cent payment")
        row["amountCents"] = int(amount)
        data[row.pop("id")] = row
    # Probe the actual insert behavior. Never retain the synthetic probe.
    with db.transaction(force_rollback=True):
        default = db.execute(
            "insert into payments(id,amount) values ('probe',1) returning currency"
        ).fetchone()[0]
    return {"schema": schema, "data": data, "insertCurrency": default}


def compare(source, target):
    """Preserve every existing value. Permit only nullable additive metadata."""
    old, new = source["schema"], target["schema"]
    diffs = []
    risks = []
    for name in sorted(old.keys() | new.keys()):
        if old.get(name) == new.get(name):
            continue
        diffs.append({"column": name, "before": old.get(name), "after": new.get(name)})
        if name not in new:
            risks.append(f"Removed column {name}")
        elif name not in old:
            if new[name]["required"] or new[name]["default"] is not None:
                risks.append(f"Unapproved backfill for {name}")
        else:
            for field in ("type", "required", "default"):
                if old[name][field] != new[name][field]:
                    risks.append(f"Changed {field} on {name}")
    if source["insertCurrency"] != target["insertCurrency"]:
        risks.append(
            f"New payments default to {target['insertCurrency']} instead of {source['insertCurrency']}"
        )
    changes = []
    previous, current = source["data"], target["data"]
    for key in sorted(previous.keys() | current.keys()):
        left, right = previous.get(key), current.get(key)
        if (
            left is None
            or right is None
            or any(value != right.get(field) for field, value in left.items())
        ):
            changes.append({"id": key, "before": left, "after": right})
    if changes:
        risks.append(f"Payment data changed on {len(changes)} rows")
    return {
        "rows": len(previous),
        "changedRows": len(changes),
        "risks": risks,
        "columns": diffs,
        "changes": changes,
    }


def run(params):
    rows = []
    for trial in MIGRATIONS:
        with psycopg.connect(**params, autocommit=True) as db:
            db.execute(INITIAL)
            before = inspect(db)
            with db.transaction():
                db.execute(trial.forward)
            upgraded = inspect(db)
            with db.transaction():
                db.execute(trial.reverse)
            down = inspect(db)
            if down != before:
                # Real before-image from this session. Never regenerate missing values.
                with db.transaction():
                    db.execute("truncate payments")
                    db.execute("insert into payments select * from snapshot")
            rows.append(
                {
                    "name": trial.name,
                    "before": before,
                    "upgraded": upgraded,
                    "down": down,
                    "final": inspect(db),
                }
            )
            db.execute("drop table payments")
    return rows


def assess(observed):
    """Compute each verdict from actual catalog and row snapshots offline."""
    rows = []
    for trial, run in zip(MIGRATIONS, observed, strict=True):
        if trial.name != run["name"] or run["final"] != run["before"]:
            raise ValueError(f"Could not verify restored state for {trial.name}")
        impact = compare(run["before"], run["upgraded"])
        reversed_ok = run["down"] == run["before"]
        if not reversed_ok:
            impact["risks"].append("Reverse migration alone lost original values")
        rows.append(
            {
                "name": trial.name,
                **impact,
                "verdict": "BLOCK" if impact["risks"] else "PASS",
                "beforeDefault": run["before"]["insertCurrency"],
                "afterDefault": run["upgraded"]["insertCurrency"],
                "downRestored": reversed_ok,
                "restored": True,
            }
        )
    return rows
