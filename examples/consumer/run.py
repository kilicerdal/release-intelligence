"""Exercise the checked-in Action on eight local, two-parent test merges."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from scripts.action_wheels import build_wheels, invoke

BASELINE = "return cents // 10 + int(cents % 10 >= 5)"
DEFECT = "return round(cents / 10)"
REPAIR = "return (cents + 5) // 10"
PASS = "MAPPED CHECKS PASSED"


class Basket:
    """An isolated consumer. Each accepted change becomes the next review's base."""

    def __init__(self, root):
        self.root = root
        self.workspace = root / "checkout"
        self.workspace.mkdir()
        self.runner = root / "runner"
        self.runner.mkdir()
        self.env = {
            "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Example",
            "GIT_AUTHOR_EMAIL": "basket@example.invalid",
            "GIT_COMMITTER_NAME": "Example",
            "GIT_COMMITTER_EMAIL": "basket@example.invalid",
        }
        self.sequence = 100
        self.git("init", "--quiet", "--template=", "--object-format=sha1", "-b", "main")
        for file in ("policy.json", "suite.json", "checks.py", "basket.py"):
            shutil.copyfile(HERE / file, self.workspace / file)
        pipeline = self.workspace / ".github/workflows/tests.yml"
        pipeline.parent.mkdir(parents=True)
        shutil.copyfile(HERE / "workflow.yml", pipeline)
        self.code = (self.workspace / "basket.py").read_text()
        if self.code.count(BASELINE) != 1:
            raise ValueError("The consumer sample has changed")
        self.git("add", ".")
        self.git("commit", "-qm", "Document the rounding rule and checks")
        workflow = yaml.safe_load(pipeline.read_text())
        steps = workflow["jobs"]["mapped-checks"]["steps"]
        self.steps = {step["id"]: step for step in steps if "id" in step}
        self.action = yaml.safe_load((ROOT / "action.yml").read_text())["runs"][
            "steps"
        ][0]

    def git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.workspace,
            env=self.env,
            text=True,
            capture_output=True,
            check=True,
            timeout=15,
        ).stdout.strip()

    def propose(self, case, files, count, *, defect=False):
        self.sequence += 1
        base = self.git("rev-parse", "main")
        self.git("checkout", "-q", "--detach", base)
        for name, value in files.items():
            data = (
                value if isinstance(value, str) else json.dumps(value, indent=2) + "\n"
            )
            (self.workspace / name).write_text(data)
        self.git("commit", "-qam", case)
        head = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "--detach", base)
        self.git("merge", "--no-ff", "-qm", "Test the proposed merge", head)
        merge = self.git("rev-parse", "HEAD")
        context = {
            "GITHUB_JOB": "mapped-checks",
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_REPOSITORY": "example/basket",
            "GITHUB_WORKFLOW_REF": "example/basket/.github/workflows/tests.yml@refs/pull/1/merge",
            "GITHUB_RUN_ID": str(self.sequence),
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": merge,
            "GITHUB_STEP_SUMMARY": str(self.root / (case + "-summary")),
            "RI_BASE": base,
            "RI_HEAD": head,
        }

        def apply(name, junit="", outcome=""):
            settings = self.steps[name]["with"]
            output = self.root / (case + "-" + name)
            values = {
                **context,
                "RI_POLICY": settings["policy"],
                "RI_SUITE": settings["suite"],
                "RI_PHASE": settings["phase"],
                "RI_JUNIT": junit,
                "RI_RUNNER_OUTCOME": outcome,
                "GITHUB_OUTPUT": str(output),
            }
            result = invoke(
                self.action,
                self.root,
                self.workspace,
                self.runner,
                values,
                self.root / (case + ".json"),
            )
            if not output.exists():
                raise RuntimeError(
                    f"The {name} step did not produce a receipt for {case}"
                )
            return result.returncode, dict(
                line.split("=", 1) for line in output.read_text().splitlines()
            )

        setup, outputs = apply("prepare")
        if setup != 0 or Path(outputs["junit"]).exists():
            raise RuntimeError("The preparation step must allocate an unused file path")
        test = subprocess.run(
            ["bash", "-eo", "pipefail", "-c", self.steps["tests"]["run"]],
            cwd=self.workspace,
            env={"PATH": self.env["PATH"], "JUNIT": outputs["junit"]},
            text=True,
            capture_output=True,
            check=False,
            timeout=15,
        )
        outcome = "success" if test.returncode == 0 else "failure"
        code, receipt = apply("review", outputs["junit"], outcome)
        if (
            receipt["tested"] != merge
            or receipt["base"] != base
            or receipt["head"] != head
            or receipt["report"] != "complete"
            or receipt["runner"] != outcome
            or receipt["checks"] != str(count)
            or receipt["decision"] != ("BLOCK" if defect else PASS)
            or receipt["transition"]
            != ("stable" if case in {"defect", "repair"} else case)
            or test.returncode != code
            or code != int(defect)
            or any(self.runner.iterdir())
        ):
            raise RuntimeError(
                f"The {case} experiment did not match the expected decision"
            )
        self.git("checkout", "-q", "main")
        if not defect:
            self.git("merge", "--ff-only", merge)
        print(
            f"{case} · runner {outcome} · {count} checks · {receipt['decision']}",
            flush=True,
        )
        return receipt


def evolve(basket):
    # Independent expectations for each merge, never generated by the checker.
    tests = json.loads((HERE / "suite.json").read_text())
    policy = json.loads((HERE / "policy.json").read_text())
    checks = (HERE / "checks.py").read_text()
    zero = "basket.Price::zero"
    tie = "basket.Price::tie"
    renamed = "basket.Price::half_cent"
    for step, plan, target, old, new in [
        (
            "add",
            {
                "test": zero,
                "requirement": "TAX-1",
                "reason": "Check zero tax on an empty order.",
            },
            [tests[0], tie, zero],
            '("tie", 105, 11)',
            '("tie", 105, 11), ("zero", 0, 0)',
        ),
        (
            "rename",
            {
                "test": tie,
                "replacement": renamed,
                "reason": "Identify the half-cent boundary in reports.",
            },
            [tests[0], renamed, zero],
            '("tie", 105, 11)',
            '("half_cent", 105, 11)',
        ),
        (
            "retire",
            {
                "test": zero,
                "reason": "Remove the temporary empty-order probe after the exercise.",
            },
            [tests[0], renamed],
            ', ("zero", 0, 0)',
            "",
        ),
    ]:
        proposal = {
            "tests": tests,
            "plan": {**plan, "operation": step, "source": "checks.py"},
        }
        before = basket.propose("plan-" + step, {"suite.json": proposal}, len(tests))
        if checks.count(old) != 1:
            raise ValueError("Unexpected consumer test source")
        checks = checks.replace(old, new)
        policy["requirements"][0]["tests"] = target
        after = basket.propose(
            "apply-" + step,
            {"suite.json": target, "policy.json": policy, "checks.py": checks},
            len(target),
        )
        if not before["plan_sha256"] or before["plan_sha256"] != after["plan_sha256"]:
            raise RuntimeError("The applied plan differs from the approved base")
        tests = target


def main():
    with tempfile.TemporaryDirectory(prefix="basket-") as temp:
        root = Path(temp).resolve()
        wheels = root / "wheels"
        wheels.mkdir()
        build_wheels(wheels)
        basket = Basket(root)
        basket.propose(
            "defect",
            {"basket.py": basket.code.replace(BASELINE, DEFECT)},
            2,
            defect=True,
        )
        basket.propose(
            "repair", {"basket.py": basket.code.replace(BASELINE, REPAIR)}, 2
        )
        evolve(basket)


if __name__ == "__main__":
    main()
