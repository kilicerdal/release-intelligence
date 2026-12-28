import argparse
from pathlib import Path

from assurance.research.collect import encode

from .compare import verify
from .protocol import DATA, run

cli = argparse.ArgumentParser(description="Replay or collect a paired local panel")
cli.add_argument("mode", choices=("verify", "collect"))
cli.add_argument("--port", type=int, default=11510)
cli.add_argument("--output", type=Path)
options = cli.parse_args()
folder = options.output or DATA
if options.mode == "collect":
    from assurance.research.design import checksum

    if not options.output or folder.exists():
        cli.error("Choose a fresh --output directory")
    run(folder, options.port)
    (folder / "seal.sha256").write_text(
        checksum((folder / "seal.json").read_bytes()) + "\n"
    )
    (folder / "report.json").write_bytes(encode(verify(folder)))
report = verify(folder)
if (folder / "report.json").read_bytes() != encode(report):
    raise SystemExit("Rescoring changed the saved outcomes")
print("Verified 288 paired replies, 12 comparisons and the independent guard")
