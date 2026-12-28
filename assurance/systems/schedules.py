"""Overlapping calls with a controlled write order and independent serial histories."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from itertools import combinations, permutations
from threading import Barrier, Event, Lock

PRINCIPAL = 10_000
CASES = {
    "two writers": (6000, 5000),
    "unrelated third writer": (6000, 5000, 1000),
    "one cent over": (3000, 3000, 3000, 1001),
    "exact four-way split": (2500, 2500, 2500, 2500),
}


@dataclass(frozen=True)
class History:
    responses: tuple[tuple[str, int], ...]
    postings: tuple[tuple[str, int], ...]

    def render(self):
        return {
            key: [list(pair) for pair in value] for key, value in asdict(self).items()
        }


def checked(requests):
    if not 1 <= len(requests) <= 4 or any(
        type(key) is not str or not key or type(cents) is not int or cents <= 0
        for key, cents in requests.items()
    ):
        raise ValueError("Expected one to four identified positive integer refunds")


def serial(requests):
    """Every call starts before any write, so every permutation is admissible."""
    checked(requests)
    histories = set()
    for order in permutations(requests):
        approved = []
        replies = {}
        for key in order:
            amount = requests[key]
            if amount + sum(cents for _, cents in approved) <= PRINCIPAL:
                replies[key] = 200
                approved.append((key, amount))
            else:
                replies[key] = 409
        histories.add(History(tuple(sorted(replies.items())), tuple(approved)))
    return histories


def observe(pool, requests, order, *, repair):
    checked(requests)
    if sorted(order) != sorted(requests):
        raise ValueError("Write order must contain each request exactly once")
    # One caller per thread. Every caller reads the same pre-write snapshot.
    reads = Barrier(len(requests), timeout=8)
    turn = [Event() for _ in order]
    lock = Lock()
    turn[0].set()
    balance = PRINCIPAL
    journal = []

    def worker(index, key):
        nonlocal balance
        amount = requests[key]
        visible = balance
        reads.wait()
        if not turn[index].wait(8):
            raise TimeoutError("Missed scheduled write")
        with lock:
            available = balance if repair else visible
            status = 409
            if amount <= available:
                balance -= amount
                status = 200
                journal.append((key, amount))
        if index + 1 < len(turn):
            turn[index + 1].set()
        return key, status

    jobs = [pool.submit(worker, i, key) for i, key in enumerate(order)]
    replies = tuple(sorted(job.result(timeout=18) for job in jobs))
    return History(replies, tuple(journal))


def minimize(pool, requests, order):
    """Exhaust all shorter subsequences before accepting a witness."""
    for size in range(1, len(order) + 1):
        for keys in combinations(order, size):
            subset = {key: requests[key] for key in keys}
            obs = observe(pool, subset, keys, repair=False)
            if obs not in serial(subset):
                return {
                    "order": list(keys),
                    "requests": subset,
                    "observed": obs.render(),
                }
    raise ValueError("No nonserial history to minimize")


def pair(pool, requests, order):
    return tuple(
        observe(pool, requests, order, repair=value) for value in (False, True)
    )


def run():
    cases = []
    traces = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for label, amounts in CASES.items():
            requests = dict(zip("ABCD"[: len(amounts)], amounts, strict=True))
            legal = serial(requests)
            orders = list(permutations(requests))
            unsafe = 0
            covered = set()
            for order in orders:
                # Repeat both versions from fresh state for every exact schedule.
                before, after = pair(pool, requests, order)
                if pair(pool, requests, order) != (before, after) or after not in legal:
                    raise ValueError("Inconsistent schedule or illegal repair")
                covered.add(after)
                witness = None
                if before not in legal:
                    unsafe += 1
                    witness = minimize(pool, requests, order)
                traces.append(
                    {
                        "case": label,
                        "requests": requests,
                        "order": list(order),
                        "candidate": before.render(),
                        "repair": after.render(),
                        "minimal": witness,
                    }
                )
            if covered != legal or unsafe != (
                len(orders) if sum(amounts) > PRINCIPAL else 0
            ):
                raise ValueError("Incomplete schedule coverage")
            cases.append(
                {
                    "name": label,
                    "writers": len(amounts),
                    "permutations": len(orders),
                    "unsafe": unsafe,
                    "legal": len(legal),
                }
            )
    return {
        "orders": len(traces),
        "repeats": 2,
        "rejected": sum(row["unsafe"] for row in cases),
        "repaired": len(traces),
        "cases": cases,
    }, traces


def replay_one(amounts, order):
    if not 1 <= len(amounts) <= 4:
        raise ValueError("Expected one to four amounts")
    requests = dict(zip("ABCD"[: len(amounts)], amounts, strict=True))
    legal = serial(requests)
    with ThreadPoolExecutor(max_workers=4) as pool:
        candidate, repair = pair(pool, requests, order)
        if pair(pool, requests, order) != (candidate, repair):
            raise ValueError("Inconsistent write order")
        return {
            "requests": requests,
            "order": list(order),
            "legalHistories": len(legal),
            "candidate": candidate.render(),
            "repair": repair.render(),
            "candidateLegal": candidate in legal,
            "repairLegal": repair in legal,
            "minimal": None if candidate in legal else minimize(pool, requests, order),
        }
