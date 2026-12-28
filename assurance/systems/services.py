"""Deliver a committed transfer over loopback to a separate PostgreSQL database.

The writer, relay and receiver are separate processes. A lost response can leave
the receiver committed and the relay pending. A durable unique event ID makes
repeating the delivery safe.
"""

import json
import os
import secrets
import socket
from contextlib import contextmanager
from multiprocessing import get_context

import psycopg

SPAWN = get_context("spawn")
OPENING = 10000
AMOUNT = 2500
CRASH = 73
BOUNDARIES = (
    ("write-open", "Debit worker exits before commit"),
    ("write-saved", "Debit worker exits after commit"),
    ("cut-request", "TCP request ends halfway through delivery"),
    ("credit-open", "Credit worker exits before commit"),
    ("credit-saved", "Credit worker exits after commit"),
    ("cut-reply", "TCP acknowledgment ends halfway through delivery"),
    ("checkpoint-open", "Relay exits before marking delivery complete"),
    ("checkpoint-saved", "Relay exits after marking delivery complete"),
)
SENDER = """
create table wallets (id text primary key, balance integer not null check(balance>=0));
create table outbox (
    id text primary key references wallets, amount integer not null check(amount>0),
    delivered boolean not null default false
);
"""
RECEIVER = """
create table receipts (id text primary key, amount integer not null check(amount>0));
create table accounts (id text primary key, balance integer not null check(balance>=0));
"""


def interrupt(phase, point):
    if phase == point:
        os._exit(CRASH)


def debit(params, key, phase):
    with psycopg.connect(**params) as db:
        created = db.execute(
            "insert into outbox(id,amount) values(%s,%s) on conflict do nothing returning id",
            (key, AMOUNT),
        ).fetchone()
        if created:
            db.execute(
                "update wallets set balance=balance-%s where id=%s", (AMOUNT, key)
            )
        elif db.execute("select amount from outbox where id=%s", (key,)).fetchone() != (
            AMOUNT,
        ):
            raise ValueError("Conflicting debit retry")
        interrupt(phase, "write-open")
    interrupt(phase, "write-saved")


def credit(params, key, cents, phase):
    with psycopg.connect(**params) as db:
        created = db.execute(
            "insert into receipts values(%s,%s) on conflict do nothing returning id",
            (key, cents),
        ).fetchone()
        if created:
            db.execute("insert into accounts values(%s,%s)", (key, cents))
        elif db.execute(
            "select amount from receipts where id=%s", (key,)
        ).fetchone() != (cents,):
            raise ValueError("Conflicting redelivery")
        interrupt(phase, "credit-open")
    interrupt(phase, "credit-saved")


def frame(kind, token, key, cents):
    return json.dumps([kind, token, key, cents], separators=(",", ":")).encode() + b"\n"


def read(stream):
    parts = bytearray()
    while len(parts) < 512:
        chunk = stream.recv(512 - len(parts))
        if not chunk:
            return bytes(parts)
        parts.extend(chunk)
    raise ValueError("Oversized test frame")


def transmit(stream, message, cut):
    stream.sendall(message[: len(message) // 2] if cut else message)
    stream.shutdown(socket.SHUT_WR)


def receive(params, key, phase, token, port):
    with socket.socket() as listener:
        listener.settimeout(12)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port.send(listener.getsockname()[1])
        port.close()
        channel, _ = listener.accept()
        with channel:
            channel.settimeout(10)
            message = read(channel)
            if not message.endswith(b"\n"):
                # An interrupted request cannot be applied.
                return
            kind, observed, identity, cents = json.loads(message)
            if (
                kind != "transfer"
                or observed != token
                or identity != key
                or type(cents) is not int
                or cents <= 0
            ):
                raise ValueError("Unexpected transfer")
            credit(params, key, cents, phase)
            transmit(channel, frame("ack", token, key, cents), phase == "cut-reply")


def relay(params, key, phase, token, port):
    with psycopg.connect(**params) as db:
        cents, delivered = db.execute(
            "select amount,delivered from outbox where id=%s", (key,)
        ).fetchone()
    if delivered and phase != "redeliver":
        raise ValueError("Unexpected repeat delivery")
    with socket.create_connection(("127.0.0.1", port), timeout=10) as stream:
        transmit(stream, frame("transfer", token, key, cents), phase == "cut-request")
        reply = read(stream)
    if reply != frame("ack", token, key, cents):
        # Without the full matching acknowledgment, the event stays pending.
        return
    with psycopg.connect(**params) as db:
        db.execute("update outbox set delivered=true where id=%s", (key,))
        interrupt(phase, "checkpoint-open")
    interrupt(phase, "checkpoint-saved")


@contextmanager
def process(target, args, expected):
    child = SPAWN.Process(target=target, args=args)
    child.start()
    try:
        yield
        child.join(timeout=18)
        if child.exitcode != expected:
            raise RuntimeError(
                f"{target.__name__} exited {child.exitcode}, expected {expected}"
            )
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=5)
        child.close()


def submit(sender, key, phase):
    with process(
        debit, (sender, key, phase), CRASH if phase.startswith("write-") else 0
    ):
        pass


def deliver(sender, receiver, key, phase):
    token = secrets.token_hex(16)
    inbound, outbound = SPAWN.Pipe(duplex=False)
    with (
        inbound,
        outbound,
        process(
            receive,
            (receiver, key, phase, token, outbound),
            CRASH if phase.startswith("credit-") else 0,
        ),
    ):
        outbound.close()
        if not inbound.poll(12):
            raise TimeoutError("Receiver failed to bind")
        port = inbound.recv()
        with process(
            relay,
            (sender, key, phase, token, port),
            CRASH if phase.startswith("checkpoint-") else 0,
        ):
            pass


def snapshot(sender, receiver, key):
    with psycopg.connect(**sender) as db:
        balance = db.execute(
            "select balance from wallets where id=%s", (key,)
        ).fetchone()[0]
        events = db.execute(
            "select amount,delivered from outbox where id=%s", (key,)
        ).fetchall()
    with psycopg.connect(**receiver) as db:
        receipts = db.execute(
            "select amount from receipts where id=%s", (key,)
        ).fetchall()
        posted = db.execute(
            "select balance from accounts where id=%s", (key,)
        ).fetchall()
    if (
        any(cents != AMOUNT for cents, _ in events)
        or receipts != posted
        or any(cents != AMOUNT for (cents,) in posted)
        or OPENING - balance != sum(cents for cents, _ in events)
    ):
        raise ValueError("Outbox, receipt and account values disagree")
    return {
        "debits": len(events),
        "credits": len(receipts),
        "pending": sum(not delivered for _, delivered in events),
        "senderCents": balance,
        "receiverCents": sum(cents for (cents,) in posted),
    }


def run(sender, receiver):
    with psycopg.connect(**sender) as db:
        db.execute(SENDER)
        for key, _ in BOUNDARIES:
            db.execute("insert into wallets values(%s,%s)", (key, OPENING))
    with psycopg.connect(**receiver) as db:
        db.execute(RECEIVER)
    rows = []
    for key, boundary in BOUNDARIES:
        submit(sender, key, key)
        if not key.startswith("write-"):
            deliver(sender, receiver, key, key)
        before = snapshot(sender, receiver, key)
        # Restart with the same identity. Only pending events require normal replay.
        submit(sender, key, "restart")
        restarted = snapshot(sender, receiver, key)
        if restarted["pending"]:
            deliver(sender, receiver, key, "restart")
        after = snapshot(sender, receiver, key)
        # A second delivery deliberately bypasses the sent flag to test deduplication.
        deliver(sender, receiver, key, "redeliver")
        repeated = snapshot(sender, receiver, key)
        converged = (
            after == repeated
            and after["debits"] == after["credits"] == 1
            and after["pending"] == 0
            and after["senderCents"] + after["receiverCents"] == OPENING
        )
        if not converged:
            raise ValueError(f"Unreconciled transfer at {boundary}")
        try:
            credit(receiver, key, AMOUNT + 1, "conflict")
        except ValueError as exc:
            if str(exc) != "Conflicting redelivery":
                raise
        else:
            raise ValueError("Receiver accepted a reused ID with different cents")
        if snapshot(sender, receiver, key) != after:
            raise ValueError("A rejected replay altered a balance")
        rows.append(
            {
                "name": key,
                "interruption": boundary,
                "before": before,
                "restart": restarted,
                "after": after,
                "redelivery": repeated,
                "converged": converged,
            }
        )
    return rows
