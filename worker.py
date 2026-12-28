"""Optional queue for local AI. PostgreSQL is authoritative. Redis only wakes workers."""

import argparse
import os
from time import sleep

from redis import Redis, RedisError

from analysis_engine import connect
from analyst import recommend


def wakeup(wait=False):
    if os.getenv("RI_REDIS") == "1":
        try:
            channel = Redis(
                host="127.0.0.1",
                port=int(os.getenv("RI_REDIS_PORT", "6379")),
                socket_connect_timeout=1,
                socket_timeout=7,
            )
            if wait:
                channel.blpop("release-intelligence:jobs", timeout=5)
            else:
                channel.lpush("release-intelligence:jobs", "wake")
            return
        except RedisError:
            pass
    if wait:
        sleep(5)


def enqueue(db):
    run = db.execute("""SELECT id FROM analyses WHERE project='northstar'
        AND NOT COALESCE((snapshot->>'probe')::boolean,false) ORDER BY id DESC LIMIT 1""").fetchone()
    if not run:
        raise ValueError("Collect a candidate first")
    return db.execute(
        """INSERT INTO jobs(analysis) VALUES (%s) ON CONFLICT(analysis)
        DO UPDATE SET state=CASE WHEN jobs.state='failed' THEN 'pending' ELSE jobs.state END RETURNING id""",
        run,
    ).fetchone()[0]


def claim(db):
    return db.execute("""UPDATE jobs SET state='running',attempts=attempts+1,updated=now()
       WHERE id=(SELECT id FROM jobs WHERE state='pending' OR (state='running' AND updated<now()-interval '10 minutes')
       ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id,analysis,attempts""").fetchone()


def process():
    with connect() as db:
        job = claim(db)
        if not job:
            return False
        key, run, attempt = job
        existing = db.execute(
            "SELECT 1 FROM recommendations WHERE analysis=%s", (run,)
        ).fetchone()
    status = "done"
    try:
        if not existing:
            recommend(run)
    except Exception as exc:  # noqa: BLE001 - isolate worker jobs and persist rejection
        print("Model job rejected", key, type(exc).__name__, flush=True)
        status = "failed"
    with connect() as db:
        db.execute(
            "UPDATE jobs SET state=%s,updated=now() WHERE id=%s AND attempts=%s",
            (status, key, attempt),
        )
    return True


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("operation", choices=["enqueue", "once", "listen"])
    args = cli.parse_args()
    if args.operation == "enqueue":
        with connect() as db:
            print("Job", enqueue(db))
        wakeup()
    else:
        while True:
            done = process()
            if args.operation == "once":
                break
            if not done:
                wakeup(True)
