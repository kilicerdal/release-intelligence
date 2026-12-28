"""Regression checks for the measured queue and mutation catalogue."""

import json
import sys
from types import SimpleNamespace

import pytest

from assurance import benchmarks as bench


@pytest.fixture
def report():
    return json.loads(bench.REPORT.read_bytes())


def test_replay_matches_saved_mutants_and_raw_queue_samples(report):
    bench.validate(report)
    rows = report["python"]["mutants"]
    expected = [[1, 2, 4], [2], [3], [4], [5], [6]]
    for row, indices in zip(rows, expected, strict=True):
        assert [i for i, r in enumerate(row["results"]) if r["failed"]] == indices
    sample = rows[3]["results"][4]
    assert sample["failed"] == ["balance"]
    assert sample["actual"]["balance"] == 95000
    assert sample["actual"]["debits"] == 1


def test_operator_separates_same_pit_bytecode_offset(report):
    rows = [r for r in report["java"] if r["index"] == 9]
    assert {r["operator"] for r in rows} == {
        "BooleanTrueReturnValsMutator",
        "BooleanFalseReturnValsMutator",
    }
    assert {r["test"] for r in rows} == {"recognizesOnlyDocumentedErrors"}


@pytest.mark.parametrize("bad", ["SURVIVED", "NO_COVERAGE", "TIMED_OUT"])
def test_pit_results_cannot_be_relabelled_as_kills(tmp_path, bad):
    path = tmp_path / "mutations.xml"
    path.write_text(bench.PIT.read_text().replace("KILLED", bad, 1))
    with pytest.raises(ValueError, match="PIT result"):
        bench.pit_grid(path)


def test_failing_control_cannot_create_a_witness(monkeypatch):
    monkeypatch.setattr(bench, "execute", lambda *_: {"outcome": "Failure"})
    with pytest.raises(ValueError, match="Invalid control"):
        bench.mutation_grid()


def test_distribution_uses_ceiling_and_pooled_wall_time():
    result = bench.distribution(list(range(192, 0, -1)), 960_000)
    assert result == {"p50": 96, "p95": 183, "p99": 191, "rate": 200}
    workers = [[100] * 24] * 4
    rows = [{"workers_us": workers, "wall_us": v} for v in (10_000, 30_000)]
    assert bench.summarize(rows, 4)["rate"] == 4800


@pytest.mark.parametrize(
    "samples,elapsed",
    [([], 1), ([1], True), ([True], 1), ([1.5], 5), ([0], 1), ([-1], 1), ([10], 9)],
)
def test_invalid_latency(samples, elapsed):
    with pytest.raises(ValueError):
        bench.distribution(samples, elapsed)


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r["scale"]["cases"].pop(),
        lambda r: r["scale"]["cases"][0]["passes"][0]["workers_us"][0].pop(),
        lambda r: r["scale"]["cases"][0]["passes"][0].update(wall_us=10),
        lambda r: r["scale"]["cases"][0].update(rate=1),
        lambda r: r["scale"]["cases"][0].update(samples_sha256="edited"),
        lambda r: r["scale"]["cases"][0].update(p99=42),
        lambda r: r["protocol"].update(size=1),
        lambda r: r["sources"].pop("schema.sql"),
        lambda r: r["java"].pop(),
        lambda r: r["python"]["mutants"][3]["results"][4]["failed"].clear(),
    ],
)
def test_reference_mismatch(report, change, monkeypatch):
    # Replay is exercised separately above. Isolate the evidence checks here.
    reference = json.loads(bench.REPORT.read_bytes())
    monkeypatch.setattr(bench, "mutation_grid", lambda: reference["python"])
    change(report)
    with pytest.raises(ValueError):
        bench.validate(report)


def test_oracle_checks_visibility_order_and_head_identity():
    assert [bench.expected(240, i)[0] for i in range(4)] == [120, 120, 40, 48]
    total, entries = bench.expected(240, 3)
    assert all(key % 10 and name == "northstar" for _, key, name in entries)
    assert [k for _, k, _ in entries] == [
        234,
        222,
        198,
        186,
        174,
        162,
        138,
        126,
        114,
        102,
        78,
        66,
    ]
    rows = [
        {
            "id": k,
            "attempt": 2,
            "scope": [project, "custom", "demo/queue", k // 2],
            "critical": ["SET-104"] if critical else [],
            "valid": True,
            "history": [],
        }
        for critical, k, project in entries
    ]
    page = {"total": total, "items": rows}
    bench.check_page(page, (total, entries))
    for field, value in [
        ("attempt", 1),
        ("valid", False),
        ("history", ["Hold"]),
        ("id", 235),
        ("critical", []),
        ("scope", ["parcel", "custom", "demo/queue", 117]),
    ]:
        altered = {**page, "items": [{**rows[0], field: value}, *rows[1:]]}
        with pytest.raises(ValueError, match="queue row"):
            bench.check_page(altered, (total, entries))
    with pytest.raises(ValueError, match="result count"):
        bench.check_page({**page, "total": total + 1}, (total, entries))


def test_disallow_external_database():
    with pytest.raises(ValueError, match="isolated drill"):
        bench.populate(
            SimpleNamespace(info=SimpleNamespace(host="localhost", user="drill")), 240
        )


def test_never_replace_existing_evidence(tmp_path, monkeypatch):
    output = tmp_path / "old.json"
    output.write_text("preserved")
    monkeypatch.setattr(sys, "argv", ["benchmarks", "run", "--out", str(output)])
    with pytest.raises(SystemExit) as result:
        bench.main()
    assert result.value.code == 2
    assert output.read_text() == "preserved"
