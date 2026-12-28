import argparse

from . import archive, project

cli = argparse.ArgumentParser(description="Verify local investigations")
cli.add_argument("mode", choices=("verify", "library"))
args = cli.parse_args()
if args.mode == "library":
    project.verify_library()
else:
    print(archive.verify()["runs"], "synthetic executions verified")
