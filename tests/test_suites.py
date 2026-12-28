"""Test controls for native failures, shard identity and lossless consolidation."""

import json
import os
import subprocess
import sys
from copy import deepcopy
from hashlib import sha256
from xml.etree import ElementTree as ET

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from assurance.suites import RECORDS, cases, native, quality, report, shards, timing
from assurance.suites.__main__ import run_probes


@pytest.mark.parametrize("preference", [None, "1"])
def test_plain_junit_locations_without_an_inherited_no_color(
    tmp_path, monkeypatch, preference
):
    monkeypatch.delenv("NO_COLOR", raising=False)
    if preference is None:
        monkeypatch.delenv("PY_COLORS", raising=False)
    else:
        monkeypatch.setenv("PY_COLORS", preference)

    def pytest_only():
        reports = native.launch(tmp_path, "pytest", 8114)
        return native.parse("pytest", reports, cases.outcomes())

    monkeypatch.setattr(native, "run", pytest_only)
    assert run_probes() == report.read("observations")["runners"]["pytest"]
    assert os.environ.get("PY_COLORS") == preference


def test_offline_receipt_recomputes_every_control_without_launching_native_runners(
    monkeypatch,
    tmp_path,
):
    def unavailable(*args, **kwargs):
        pytest.fail("offline command must not launch applications")

    monkeypatch.setattr(native, "run", unavailable)
    monkeypatch.setattr(timing, "cluster", unavailable)
    result = report.verify()
    assert result["native"]["executions"] == 42
    assert result["native"]["maintenanceExecutions"] == 12
    assert result["native"]["repaired"] == result["native"]["detected"] == 21
    assert [row["decision"] for row in result["shards"]] == ["COMPLETE"] + 8 * ["BLOCK"]

    # The runner uses the live POM. The earlier study must still identify its own bytes.
    for name in (report.POM, report.ARCHIVED_POM, report.ACTIVE_BUILD):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((report.ROOT / name).read_bytes())
    assert (
        report.pom_input(tmp_path) == report.read("observations")["inputs"][report.POM]
    )
    archived = tmp_path / report.ARCHIVED_POM
    current = tmp_path / report.POM
    manifest = tmp_path / report.ACTIVE_BUILD
    original = archived.read_bytes()
    archived.write_bytes(current.read_bytes())
    with pytest.raises(ValueError, match="Original v10 Maven input"):
        report.pom_input(tmp_path)
    archived.write_bytes(original)
    current.write_bytes(current.read_bytes().replace(b"5.13.4", b"5.13.5"))
    with pytest.raises(ValueError, match="reviewed fingerprint"):
        report.pom_input(tmp_path)
    # Recomputing the live digest cannot silently approve a new library or test plan.
    changed = json.loads(manifest.read_bytes())
    changed["sha256"] = sha256(current.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="Only reviewed compiler"):
        report.pom_input(tmp_path)


@pytest.mark.parametrize("language", cases.LANGUAGES)
def test_fixture_is_typed_and_repaired_assertions_survive_retargeting(language):
    for key in cases.FAULTS:
        for build in cases.BUILDS:
            item = cases.Probe(key, build)
            body = cases.adapt(item, language, 49001)
            if language == "pytest":
                compile(body, "fixture.py", "exec")
                assert "assert actual ==" in body
                assert ("target(" in body) == (build == "faulty")
            else:
                assert "8114" not in body
                assert f"http://127.0.0.1:49001/{item.name}/accounts" in body
            assert (native.assertion_line(item, language) is None) == (
                build == "repaired"
            )
        with pytest.raises(ValueError):
            cases.Probe(key, "arbitrary")
    with pytest.raises(ValueError):
        cases.adapt(cases.probes()[0], language, "1234/accounts")


@pytest.mark.parametrize("language", cases.LANGUAGES)
def test_replacing_the_assertion_with_any_red_failure_cannot_earn_credit(language):
    item = cases.Probe("timeout", "faulty")
    pair = {"expected": {"balance": 97500}, "actual": {"balance": 95000}}
    line = native.assertion_line(item, language)
    failure = ET.Element("failure")
    if language == "pytest":
        failure.set("message", "{'balance': 95000} != {'balance': 97500}")
        failure.text = f"test_{item.name}.py:{line}: AssertionError"
    elif language == "Playwright":
        failure.set("type", "expect.toBe")
        failure.text = (
            f"Expected: 97500\nReceived: 95000\nat {item.name}.spec.ts:{line}:3"
        )
    else:
        failure.set("type", "org.opentest4j.AssertionFailedError")
        failure.set("message", "expected: <97500> but was: <95000>")
        failure.text = f"at ri.{item.name}Test.settle({item.name}Test.java:{line})"
    assert native.check_failure(language, item, pair, failure)
    assert not native.check_failure(
        language, item, {**pair, "actual": {"balance": 9500}}, failure
    )
    failure.text = failure.text.replace(f":{line}", f":{line + 1}")
    assert not native.check_failure(language, item, pair, failure)
    failure.set("message", "Test timeout of 10000ms exceeded")
    with pytest.raises(native.NativeError, match="timeout"):
        native.check_failure(language, item, pair, failure)


@pytest.mark.parametrize(
    "key,old,new",
    [
        ("high", [504, 200], [504, 409]),
        ("funds", [409, 409], [504, 200]),
        ("exact", [200], [409]),
    ],
)
def test_playwright_sequence_diff_must_preserve_order(key, old, new):
    probe = cases.Probe(key, "faulty")
    line = native.assertion_line(probe, "Playwright")
    fail = ET.Element("failure", type="expect.toEqual")
    fail.text = (
        "Array [\n"
        + "\n".join([f" -   {v}," for v in old] + [f" +   {v}," for v in new])
        + f"\n]\nat {probe.name}.spec.ts:{line}:2"
    )
    case = {"expected": {"statuses": old}, "actual": {"statuses": new}}
    assert native.check_failure("Playwright", probe, case, fail)
    fail.text = fail.text.replace(str(new[-1]), "500")
    assert not native.check_failure("Playwright", probe, case, fail)


@pytest.mark.parametrize("problem", ["compile", "timeout", "runner"])
def test_build_failures_cannot_be_classified_as_business_failures(
    tmp_path, monkeypatch, problem
):
    def run(cmd, **kwargs):
        if problem == "timeout":
            raise subprocess.TimeoutExpired(cmd, 90)
        if problem == "runner":
            raise OSError("missing binary")
        return subprocess.CompletedProcess(cmd, 1, "COMPILATION ERROR", "")

    monkeypatch.setattr(native.subprocess, "run", run)
    with pytest.raises(native.NativeError) as err:
        native.launch(tmp_path, "REST Assured", 1333)
    assert err.value.kind == problem


@pytest.mark.parametrize("change", ["remove", "repeat", "repair", "line", "signature"])
def test_offline_summary_requires_exact_runner_inventory(change):
    receipts = report.read("observations")["runners"]
    values = receipts["Playwright"]
    if change == "remove":
        values.pop()
    elif change == "repeat":
        values[1] = values[0]
    elif change == "repair":
        values[1]["result"] = "balance"
    elif change == "line":
        values[0]["line"] += 1
    else:
        values[0]["result"] = "statuses"
    with pytest.raises(ValueError, match="execution record"):
        quality.summarize(receipts)


@pytest.mark.parametrize(
    "field,new",
    [
        ("environment", "different-host"),
        ("revision", "f" * 40),
        ("workflow", "another-workflow"),
        ("attempt", 4),
        ("run", 999),
    ],
)
def test_four_green_reports_with_one_wrong_identity_block(field, new):
    plan, rows = shards.sample()
    rows[1][field] = new
    analysis = shards.check(plan, rows)
    assert analysis["observed"] == analysis["expected"] == analysis["unique"] == 12
    assert analysis["decision"] == "BLOCK" and field in analysis["issues"][0]


def test_reordered_success_has_stable_report_digest():
    plan, rows = shards.sample()
    assert shards.check(plan, rows) == shards.check(plan, list(reversed(rows)))
    rows[0]["attempt"] = True
    with pytest.raises(ValueError):
        shards.check(plan, rows)


@settings(max_examples=80, deadline=None)
@given(st.lists(st.integers(0, 3), max_size=7))
def test_each_required_partition_must_arrive_once(indices):
    plan, rows = shards.sample()
    result = shards.check(plan, [rows[i] for i in indices])
    assert (result["decision"] == "COMPLETE") == (sorted(indices) == [0, 1, 2, 3])


def test_duplicates_and_swapped_cases_fail_with_equal_totals():
    plan, rows = shards.sample()
    prior = rows[0]["report"]
    rows[0]["report"] = rows[-1]["report"]
    repeated = shards.check(plan, rows)
    assert "Repeated test identity" in repeated["issues"]
    assert repeated["unique"] == 9 and repeated["observed"] == 12
    rows[-1]["report"] = prior
    swapped = shards.check(plan, rows)
    assert swapped["unique"] == 12 and swapped["decision"] == "BLOCK"
    assert all("Misassigned" in msg for msg in swapped["issues"])


@pytest.mark.parametrize(
    "change",
    ["duplicate", "nested", "skipped", "error", "failure", "removed", "wrong-total"],
)
def test_untrusted_report_is_never_enough_to_define_the_test_inventory(change):
    plan, rows = shards.sample()
    node = ET.fromstring(rows[-1]["report"])
    if change == "duplicate":
        node[0].set("name", node[1].get("name"))
    elif change == "removed":
        node.remove(node[0])
        node.set("tests", "2")
    elif change == "wrong-total":
        node.set("tests", "5")
    elif change == "nested":
        ET.SubElement(ET.SubElement(node[0], "system-out"), "failure")
    else:
        ET.SubElement(node[0], change)
    rows[-1]["report"] = ET.tostring(node, encoding="unicode")
    assert shards.check(plan, rows)["decision"] == "BLOCK"


def test_ambiguous_plan_rejected_without_trusting_reports():
    plan, rows = shards.sample()
    plan["shards"]["catalog"][0] = plan["shards"]["returns"][0]
    with pytest.raises(ValueError):
        shards.check(plan, rows)


@pytest.mark.parametrize(
    "kind,exitcode", [("complete", 0), ("missing", 1), ("invalid", 2)]
)
def test_shard_cli_returns_explicit_nonzero_for_blocks_and_invalid_input(
    tmp_path, kind, exitcode
):
    _, rows = shards.sample()
    path = tmp_path / "input.json"
    path.write_text(
        json.dumps(rows if kind == "complete" else rows[1:])
        if kind != "invalid"
        else '{"revision":"a","revision":"b"}'
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "assurance.suites",
            "shards",
            "--plan",
            str(RECORDS / "plan.json"),
            "--reports",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode == exitcode
    if kind != "invalid":
        assert json.loads(result.stdout)["decision"] == (
            "COMPLETE" if kind == "complete" else "BLOCK"
        )


def test_consolidation_retains_each_language_and_fault_and_replays_exact_detections():
    rows = report.read("maintenance")
    advice = quality.assess(rows)
    assert (
        advice["tested"],
        advice["recommended"],
        advice["detected"],
        advice["missed"],
    ) == (27, 21, 7, 0)
    assert len(advice["weak"]) == len(advice["redundant"]) == 3
    assert all("status_only" in key for key in advice["weak"])
    assert all("full_copy" in key for key in advice["redundant"])
    kept = [r for r in rows if r["name"] in advice["keep"]]
    assert {r["language"] for r in kept} == set(cases.LANGUAGES)
    assert quality.assess(kept)["detected"] == advice["detected"]
    assert {tuple(sorted(g)) for g in advice["equivalentAcrossLanguages"]} == {
        tuple(sorted(g))
        for g in quality.assess(rows[::-1])["equivalentAcrossLanguages"]
    }


def test_cannot_drop_an_uncovered_weak_control_or_a_unique_assertion():
    weak = next(r for r in report.read("maintenance") if not r["caught"])
    lone = quality.assess([weak])
    assert lone["recommended"] == 1 and lone["missed"] == 1
    unrelated = {
        **weak,
        "name": "different",
        "operation": "other",
        "assertions": ["statuses", "balance"],
        "caught": weak["against"],
    }
    assert quality.assess([weak, unrelated])["recommended"] == 2
    with pytest.raises(ValueError):
        quality.assess([weak, weak])
    with pytest.raises(ValueError):
        quality.assess([{**weak, "repaired": False}])
    with pytest.raises(ValueError):
        quality.assess([{**weak, "caught": ["unseen"]}])


def test_controlled_suite_requires_coverage_and_both_measured_savings():
    observed = timing.summarize(report.read("observations")["timing"])
    assert [row["missed"] for row in observed["profiles"]] == [0, 6, 0]
    faster = deepcopy(observed)
    for k in ("coldMs", "warmMs"):
        faster["profiles"][-1][k] = faster["profiles"][0][k] * 0.8
    proposal = timing.choose([timing.FIXED_PATH], faster)
    assert len(proposal["presubmit"]) == 8 and len(proposal["release"]) == 12
    assert len(timing.choose(["unknown.py"], faster)["presubmit"]) == 12
    assert len(timing.choose([], faster)["presubmit"]) == 12
    faster["profiles"][-1]["coldMs"] = faster["profiles"][0]["coldMs"]
    assert len(timing.choose([timing.FIXED_PATH], faster)["presubmit"]) == 12


@pytest.mark.parametrize(
    "change",
    [
        "cold",
        "warm",
        "missing",
        "extra",
        "fault",
        "partial",
        "negative",
        "nan",
        "zero",
        "startup",
        "sum",
    ],
)
def test_timing_report_rejects_stale_or_unreconciled_measurements(change):
    record = report.read("observations")["timing"]
    trials = record["samples"]["Full"]
    row = trials["cold"][0]
    if change in ("cold", "warm"):
        del trials[change]
    elif change == "missing":
        trials["cold"].pop()
    elif change == "extra":
        trials["warm"].append(row)
    elif change == "fault":
        row["detected"].pop()
    elif change == "partial":
        row["observations"] -= 1
    elif change == "negative":
        row["setupMs"] = -1
    elif change == "nan":
        row["shutdownMs"] = float("nan")
    elif change == "zero":
        row["shutdownMs"] = 0
    elif change == "startup":
        trials["warm"][0]["startupMs"] = 1
    else:
        row["elapsedMs"] += 10
    with pytest.raises(ValueError):
        timing.summarize(record)
