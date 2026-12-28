"""Bundle executable controls, typed outcomes and source differences."""

import difflib
import hashlib
import inspect
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from assurance.research.collect import encode

from . import DATA, lab

CASES = DATA.parent / "v11/benchmark-cases.json"


def checked():
    """Compare each live result with the prior release before reporting totals."""
    expected = CASES.read_bytes()
    if hashlib.sha256(expected).hexdigest() != lab.CASE_DIGEST:
        raise ValueError("Case inventory changed")
    records = lab.observations()
    if encode(records) != expected:
        reference = json.loads(expected)
        for domain, group in reference.items():
            for index, case in enumerate(group):
                if encode(records[domain][index]) != encode(case):
                    raise ValueError(f"Benchmark changed at {domain} case {index}")
        raise ValueError("Case inventory mismatch")
    data = lab.benchmark(records)
    if encode(data) != (DATA / "benchmark.json").read_bytes():
        raise ValueError("The domain benchmark changed")
    for group in data["domains"]:
        if (
            group["detected"] == 0
            or group["controlPass"] == 0
            or group["repaired"] != group["cases"]
        ):
            raise ValueError("Missing positive or negative control")
    return data, records


def verify():
    return checked()[0]


def package():
    data, records = checked()
    code = Path(lab.__file__).read_bytes()
    diff = "".join(
        difflib.unified_diff(
            inspect.getsource(lab.candidate).splitlines(True),
            inspect.getsource(lab.repair).splitlines(True),
            fromfile="candidate",
            tofile="repair",
        )
    )
    contents = {
        "results.json": encode(data),
        "run.py": code,
        "repair.diff": diff.encode(),
        "observations.json": encode(records),
    }
    guide = [
        "# Release Intelligence · Investigation",
        "Synthetic control implementations · Python 3.11 or newer · Standard library only.",
        "Check the extracted files with shasum -a 256 -c SHA256SUMS. Read run.py, then run python3 run.py --verify to compare the fresh benchmark with results.json. Inspect repair.diff for the source comparison. Run python3 run.py --domain payments --case 0 for one case. Other case numbers range from 0 to 79.",
        "The examples exercise five specific programming errors. The two builds operate on the same deterministic inputs. A passing repair establishes only the covered behavior. This package reproduces the benchmark separately from the database, browser, historical and model studies.",
    ]
    for row in data["domains"]:
        guide.extend(
            [
                f"## {row['requirement']} · {row['title']}",
                row["rule"],
                row["assertion"],
                f"Candidate mismatches {row['detected']} of {row['cases']}. Repair matches {row['repaired']} of {row['cases']}.",
                row["fix"],
            ]
        )
    contents["README.md"] = ("\n\n".join(guide) + "\n").encode()
    contents["LICENSE"] = (DATA.parents[1] / "LICENSE").read_bytes()
    contents["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(raw).hexdigest()}  {path}\n"
        for path, raw in sorted(contents.items())
    ).encode()
    out = io.BytesIO()
    with ZipFile(out, "w") as archive:
        for name, body in sorted(contents.items()):
            item = ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, body, compress_type=ZIP_DEFLATED)
    return out.getvalue()


def show(domain, index):
    if domain not in lab.TRIALS or type(index) is not int or not 0 <= index < 80:
        raise ValueError("Unknown domain or case")
    _, records = checked()
    result = records[domain][index]
    return {
        **result,
        "domain": domain,
        "fingerprint": hashlib.sha256(
            json.dumps(result, sort_keys=True).encode()
        ).hexdigest(),
    }
