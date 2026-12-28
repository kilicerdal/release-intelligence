"""Two independent changes, a sequential retry, and a shared receipt contract."""

from itertools import product

TRANSFER = "P17"
AMOUNT = 2500
OPENING = 100_000


def token(transfer: str, version: str, attempt: int) -> str:
    if version == "v1":
        return transfer
    if version == "v2":
        return f"{transfer}@{attempt}"
    raise ValueError("Unrecognized service version")


def send(retry: bool, version: str, *, lost_reply: bool, stable: bool = False):
    """After a lost reply, the prior client looks up status. PR 201 resends instead."""
    attempts = 2 if retry and lost_reply else 1
    debits = {}
    trace = []
    for n in range(1, attempts + 1):
        key = token(TRANSFER, "v1" if stable else version, n)
        result = "replayed" if key in debits else "posted"
        debits[key] = AMOUNT
        trace.append({"attempt": n, "token": key, "result": result})
    return {
        "trace": trace,
        "balance": OPENING - sum(debits.values()),
        "passed": sum(debits.values()) == AMOUNT,
    }


def combinations():
    """Execute the full toggle cross-product with lost replies and clean replies."""
    rows = []
    for index, (retry, scoped) in enumerate(product((False, True), repeat=2)):
        version = "v2" if scoped else "v1"
        rows.append(
            {
                "build": ("Base", "PR 202", "PR 201", "Combined")[index],
                "retry": retry,
                "scoped": scoped,
                "timeout": send(retry, version, lost_reply=True),
                "clean": send(retry, version, lost_reply=False),
                "repair": send(retry, version, lost_reply=True, stable=True),
            }
        )
    return rows


def encode(revision: str):
    base = {"transfer": TRANSFER, "currency": "USD"}
    legacy = {"cents": AMOUNT}
    modern = {"amount": {"minor": AMOUNT, "scale": 2}}
    if revision == "legacy":
        return {**base, **legacy}
    if revision == "nested":
        return {**base, **modern}
    if revision == "dual":
        return {**base, **legacy, **modern}
    raise ValueError("Unsupported write format")


def read(receipt: dict, reader: str) -> int | None:
    """A reader must recover the amount. The old binary only understands cents."""
    if receipt.get("currency") != "USD" or receipt.get("transfer") != TRANSFER:
        return None
    cents = receipt.get("cents")
    if reader == "v2":
        if "amount" in receipt:
            amount = receipt["amount"]
            if not isinstance(amount, dict) or amount.get("scale") != 2:
                return None
            minor = amount.get("minor")
            if "cents" in receipt and (type(cents) is not int or cents != minor):
                return None
            cents = minor
    elif reader != "v1":
        raise ValueError("Unsupported reader version")
    return cents if type(cents) is int and cents > 0 else None


def migration(receipts: dict):
    return [
        {
            "format": revision,
            "record": record,
            "forward": read(record, "v2") == AMOUNT,
            "rollback": read(record, "v1") == AMOUNT,
        }
        for revision, record in sorted(receipts.items())
    ]


def recovery():
    return migration(
        {revision: encode(revision) for revision in ("legacy", "nested", "dual")}
    )


def release_gate():
    """Run each binary composition under all four flag combinations."""
    builds = (
        ("Base", False, False),
        ("PR 201", True, False),
        ("PR 202", False, True),
        ("Combined", True, True),
    )
    return [
        {
            "build": name,
            "retry": retry,
            "scoped": scoped,
            "observation": send(
                client and retry,
                "v2" if service and scoped else "v1",
                lost_reply=True,
            ),
        }
        for (name, client, service), (retry, scoped) in product(
            builds, product((False, True), repeat=2)
        )
    ]
