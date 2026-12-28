"""Derive local comparison bands from independent, fresh clusters."""

from statistics import median

from assurance.lab.durable import drill
from assurance.replay import encoded


def summarize(results):
    if len(results) < 3:
        raise ValueError("At least three baseline rounds and one validation round")
    bands = {}
    for name in ("ordinary", "storm", "burst"):
        rows = [r["load"][name] for r in results]
        if not all(
            row["passed"]
            and row["requests"] == rows[0]["requests"]
            and row["seed"] == rows[0]["seed"]
            for row in rows
        ):
            raise ValueError("Incomparable workload")
        latencies = [r["p95_ms"] for r in rows]
        # Local investigation trigger only. A separate run is kept out of calibration.
        baseline = median(latencies)
        bands[name] = {
            "p95_ms": latencies,
            "median": baseline,
            "review_above_ms": round(2 * baseline, 2),
        }
    return bands


def run():
    baselines = [drill() for _ in range(3)]
    bands = summarize(baselines)
    validation = drill()
    for name, band in bands.items():
        reading = validation["load"][name]["p95_ms"]
        band["validation_ms"] = reading
        band["review"] = reading > band["review_above_ms"]
    return {
        "bands": bands,
        "baselines": [d["load"] for d in baselines],
        "validation": validation["load"],
    }


if __name__ == "__main__":
    print(encoded(run()).decode())
