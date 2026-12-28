import argparse
import json

from . import report
from .packages import PACKAGES, ROOT, run
from .qualification import metrics
from .selection import map_probes

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=["verify", "show"])
args = parser.parse_args()
if args.mode == "verify":
    if report() != json.loads((ROOT / "evaluation/v8.0/rollout.json").read_text()):
        raise SystemExit("Recorded rollout differs from the replay")
    if map_probes() != json.loads((ROOT / "evaluation/v8.0/probes.json").read_text()):
        raise SystemExit("Incident room controls differ from the executed probes")
    actual = metrics()
    if any(row["status"] != "Killed" for row in actual["mutations"]):
        raise SystemExit("A release policy mutation survived")
    saved = (ROOT / "evaluation/v8.4/rollout-metrics.json").read_text()
    if json.dumps(actual, sort_keys=True) != json.dumps(
        json.loads(saved), sort_keys=True
    ):
        raise SystemExit(
            "Release metrics, policy witnesses or generated checks changed"
        )
    print(
        len(actual["mutations"]),
        "policy mutations detected,",
        len(actual["regressions"]),
        "generated regressions verified",
    )
    for package in PACKAGES:
        print(package, run(package), "reviewed cases")
else:
    print(json.dumps(report(), indent=2))
