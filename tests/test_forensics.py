"""Independent expectations for the v7.2 through v7.4 synthetic experiments."""

import hashlib
import io
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import localcontext
from zipfile import ZipFile

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from assurance.forensics import Scenario, bundle, report
from assurance.forensics.quality import (
    AMOUNT,
    FIELDS,
    Rule,
    accepted_fee,
    compare,
    cross_check,
    effectiveness,
    exact,
    execute,
    payment_test,
    process,
)
from assurance.forensics.reproduction import (
    BASE,
    CANDIDATE,
    export_day,
    isolate,
    minimize,
    run_suite,
)


def test_experiments_are_independent_and_repeatable():
    baseline = report()
    assert list(baseline) == ["tests", "reproduction", "payments"]
    assert [len(rows) for rows in baseline.values()] == [6, 6, 6]
    checks = [row for rows in baseline.values() for row in rows]
    assert len({row["id"] for row in checks}) == 18
    for row in checks:
        assert row["detected"] is row["repaired"] is True, row["id"]
        assert row["finding"] and row["control"] and row["evidence"]
    assert json.loads(json.dumps(baseline, allow_nan=False)) == baseline
    with ThreadPoolExecutor(max_workers=3) as pool:
        assert all(r == baseline for r in pool.map(lambda _: report(), range(6)))
    baseline["tests"][2]["evidence"]["policy"]["fee"] = 0
    assert report()["tests"][2]["evidence"]["policy"]["fee"] == 311


def test_no_assertions_or_unbounded_assertions_cannot_establish_coverage():
    receipt = process(AMOUNT, "base")
    for body in [lambda p: None, lambda p: p.expect(Rule("fee"))]:
        trial = execute(receipt, body)
        assert trial["runner_passed"]
        assert not trial["complete"]
        assert set(trial["missing"]) == FIELDS


def test_early_return_hides_success_only_but_controls_record_actuals():
    receipt = process(AMOUNT, "base")

    def guarded(p):
        payment_test(p, skip_on_success=True)

    trial = execute(receipt, guarded)
    assert trial["runner_passed"] and trial["missing"] == ["charged", "fee"]
    trial = execute({**receipt, "status": 500}, guarded)
    assert not trial["runner_passed"] and trial["complete"]
    assert trial["assertions"]["status"]["observed"] == 500


def test_bad_obligations_cannot_silently_pass():
    receipt = process(AMOUNT, "base")
    with pytest.raises(ValueError):
        execute(receipt, payment_test, set())
    with pytest.raises(ValueError):
        execute(receipt, payment_test, {"typo"})
    with pytest.raises(ValueError, match="Duplicate"):
        execute(receipt, lambda p: (payment_test(p), payment_test(p)))
    with pytest.raises(ValueError):
        Rule("fee", 100, 90)
    with pytest.raises(ValueError):
        Rule("status", True, 200)
    with pytest.raises(ValueError):
        compare(Rule("fee"), Rule("status"))


@pytest.mark.parametrize(
    ("a", "b", "relation"),
    [
        (exact("fee", 311), Rule("fee", 0, 311), "weakened"),
        (exact("fee", 311), Rule("fee", 311), "weakened"),
        (Rule("fee", 1), Rule("fee"), "weakened"),
        (Rule("fee", None, 311), exact("fee", 310), "strengthened"),
        (Rule("fee", 0, 300), Rule("fee", 1, 400), "changed"),
        (exact("fee", 311), exact("fee", 310), "changed"),
        (Rule("fee"), Rule("fee"), "unchanged"),
    ],
)
def test_interval_relation(a, b, relation):
    assert compare(a, b) == relation


def test_processor_and_test_change_are_evaluated_in_all_four_combinations():
    result = cross_check(310)
    rows = result["matrix"]
    assert result["masked"]
    assert rows["base"]["base_tests"] and not rows["base"]["candidate_tests"]
    assert not rows["candidate"]["base_tests"] and rows["candidate"]["candidate_tests"]
    assert rows["base"]["meets_policy"] and not rows["candidate"]["meets_policy"]
    assert rows["candidate"]["receipt"] == {"fee": 310, "charged": 10330, "status": 200}
    assert not cross_check(311)["masked"]
    assert not cross_check(999)["masked"]


@settings(max_examples=200)
@given(st.integers(min_value=1, max_value=10**12))
def test_decimal_policy_independent_of_ambient_precision_and_matches_integer_repair(n):
    with localcontext() as ctx:
        ctx.prec = 4
        expected = accepted_fee(n)
    assert process(n, "base")["fee"] == expected
    assert expected - process(n, "candidate")["fee"] in (0, 1)


def test_rounding_half_up_tie_and_both_neighbors():
    assert [accepted_fee(x) for x in (199, 200, 201)] == [40, 41, 41]
    assert [process(x, "candidate")["fee"] for x in (199, 200, 201)] == [40, 40, 40]


def test_history_credits_only_defects_with_passing_repairs():
    history = effectiveness()
    assert history["detections"] == {
        "http": 1,
        "fee": 2,
        "posted amount": 3,
        "full receipt": 4,
    }
    assert [row["release"] for row in history["releases"]] == ["R1", "R2", "R3", "R4"]
    assert not any(row["false_alarms"] for row in history["releases"])


def test_minimized_sequence_and_exact_signature_reproduce_ten_times():
    order = Scenario().order()
    assert len(order) == len(set(order)) == 100
    assert order[48] == "refund-in-euros"
    assert order[79] == "statement-in-dollars"
    target = ["statement-in-dollars expected 50.00 USD, received 50.00 EUR"]
    assert run_suite(order, isolated=False) == target
    assert not run_suite(order, isolated=True)
    assert not run_suite(Scenario(seed=7101).order(), isolated=False)
    result, calls = minimize(
        order, lambda ids: run_suite(ids, isolated=False) == target
    )
    assert result == ["refund-in-euros", "statement-in-dollars"]
    assert calls < len(order)
    assert all(not run_suite([item], isolated=False) for item in order)
    for _ in range(10):
        assert run_suite(result, isolated=False) == target
        assert not run_suite(result, isolated=True)
        assert not run_suite(result[::-1], isolated=False)


def test_minimizer_preserves_predicate_and_handles_irreducible_runs():
    with pytest.raises(ValueError):
        minimize(["pass"], lambda rows: "fail" in rows)
    assert minimize([1], lambda rows: True)[0] == []
    assert minimize([1, 2, 3], lambda rows: len(rows) == 3)[0] == [1, 2, 3]
    items = ["skip", "wrong-reason", "open", "close", "skip"]

    def fails(rows):
        return (
            "open" in rows
            and "close" in rows
            and rows.index("open") < rows.index("close")
        )

    assert minimize(items, fails)[0] == ["open", "close"]


def test_change_attribution_requires_both_directions():
    stamp = "2026-03-01T00:01:00Z"
    shift = isolate(BASE, CANDIDATE, lambda env: export_day(stamp, env, repaired=False))
    assert shift["base"] == "2026-03-01" and shift["candidate"] == "2026-02-28"
    assert shift["causes"] == ["offset_minutes"]
    assert (
        isolate(BASE, CANDIDATE, lambda env: export_day(stamp, env, repaired=True))[
            "causes"
        ]
        == []
    )
    joint = isolate(
        BASE, CANDIDATE, lambda e: str(e.locale == "fr-FR" and e.runtime == "B")
    )
    assert joint["base"] != joint["candidate"] and not joint["causes"]
    with pytest.raises(ValueError):
        export_day("2026-03-01", BASE, repaired=False)


def test_bundle_has_only_reviewable_files_and_replays_offline(tmp_path):
    payload = bundle()
    assert payload == bundle()
    with ZipFile(io.BytesIO(payload)) as archive:
        assert set(archive.namelist()) == {
            "README.txt",
            "SHA256SUMS",
            "inputs.json",
            "evidence.json",
            "replay.py",
            "LICENSE",
            "forensics/LICENSE",
            "forensics/replay.py",
            "forensics/quality.py",
            "forensics/payments.py",
            "forensics/reproduction.py",
            "forensics/archive.py",
            "forensics/__init__.py",
            "forensics/common.py",
        }
        assert json.loads(archive.read("inputs.json")) == Scenario().inputs()
        assert json.loads(archive.read("evidence.json")) == report()
        archive.extractall(tmp_path)
    cmd = [sys.executable, "-I", "-S", "replay.py"]

    def replay():
        return subprocess.run(
            cmd, check=False, cwd=tmp_path, timeout=12, capture_output=True, text=True
        )

    first = replay()
    assert first.returncode == 0 and "18 paired controls reproduced" in first.stdout
    evidence = tmp_path / "evidence.json"
    manifest = tmp_path / "SHA256SUMS"
    digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
    evidence.write_text("{}")
    changed = replay()
    assert changed.returncode and "Checksum mismatch" in changed.stderr
    manifest.write_text(
        manifest.read_text().replace(digest, hashlib.sha256(b"{}").hexdigest())
    )
    different = replay()
    assert different.returncode and "Observed results differ" in different.stderr


def test_bundle_cli_refuses_overwrite(tmp_path):
    path = tmp_path / "lab.zip"
    cmd = [sys.executable, "-m", "assurance.forensics", "--bundle", str(path)]
    subprocess.run(cmd, check=True, timeout=15)
    assert path.read_bytes() == bundle()
    again = subprocess.run(cmd, check=False, timeout=15, capture_output=True, text=True)
    assert again.returncode and "Cannot create archive" in again.stderr
