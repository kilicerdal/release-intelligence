"""Gate fresh mutation and resilience results without advancing the archived study."""

import argparse
from pathlib import Path
from xml.etree import ElementTree as ET

from assurance.replay import encoded


def pit(path):
    mutations = ET.parse(path).getroot().findall("mutation")
    if len(mutations) < 9 or any(
        row.get("status") != "KILLED"
        or row.get("detected") != "true"
        or row.findtext("mutatedClass") != "ri.LegacyReceipt"
        or not row.findtext("killingTest")
        for row in mutations
    ):
        raise ValueError("Incomplete or surviving Java mutations")
    print(f"Java mutations · {len(mutations)} killed, 0 survived")


def python_mutants(result):
    rows = result["results"]
    if (
        len({r["mutant"] for r in rows}) != 6
        or len(rows) != 6
        or any(row["status"] != "Killed" or not row.get("killed_by") for row in rows)
    ):
        raise ValueError("Incomplete or surviving Python mutations")
    print(f"Python mutations · {len(rows)} killed, 0 survived")


def recovery(result):
    crash = result["crash"]
    migration = result["migration"]
    if (
        crash["after_restart"] != crash["after_retry"]
        or migration["snapshot"] != migration["recovered"]
        or not all(item["state"] == "settled" for item in result["events"]["timeline"])
        or not all(
            result["load"][key]["passed"] for key in ("storm", "ordinary", "burst")
        )
        or result["load"]["storm"]["amounts_sha256"]
        != result["load"]["ordinary"]["amounts_sha256"]
    ):
        raise ValueError("Recovery evidence does not reconcile")
    print(
        "Recovery · crash, reordered events, migration, restore and 3 workloads passed"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("check", choices=("pit", "mutations", "recovery"))
    cli.add_argument("path", type=Path)
    args = cli.parse_args()
    if args.check == "pit":
        pit(args.path)
    elif args.check == "mutations":
        from assurance.lab.properties import audit

        result = audit()
        args.path.write_bytes(encoded(result))
        python_mutants(result)
    else:
        from assurance.lab.durable import drill

        result = drill()
        args.path.write_bytes(encoded(result))
        recovery(result)
