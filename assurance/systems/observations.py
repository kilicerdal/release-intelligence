"""Create all three databases in a new private cluster and run each failure drill."""

import os

import psycopg
from psycopg import sql

from assurance.lab.durable import cluster

from . import migrations, services


def capture():
    # Neither a project DSN nor a libpq override may redirect a destructive drill.
    unsafe = {
        "PGHOSTADDR",
        "PGSERVICE",
        "PGOPTIONS",
        "PGSERVICEFILE",
        "PGHOST",
        "PGPORT",
    }
    if any(os.environ.get(key) for key in unsafe):
        raise ValueError(
            "Clear PostgreSQL connection overrides before starting the private drill"
        )
    with cluster() as params:
        with psycopg.connect(**params, autocommit=True) as db:
            for name in ("ri_migrations", "ri_debit", "ri_credit"):
                db.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        return {
            "migrations": migrations.run({**params, "dbname": "ri_migrations"}),
            "services": services.run(
                {**params, "dbname": "ri_debit"}, {**params, "dbname": "ri_credit"}
            ),
        }
