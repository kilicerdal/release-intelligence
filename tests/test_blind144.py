"""Verify the frozen direct sample, first-response bindings and error directions."""

import json
import shutil
from collections import Counter

import pytest

from scripts import blind144 as blind

SEAL = "6df829e9df12b9430e6f6ff885c630b12c88bd72d1e457f00bb72ef038512a5c"


def test_packets_are_disjoint_balanced_and_label_free():
    past = [
        blind.read(blind.ROOT / f"evaluation/{name}/cases.json")["cases"]
        for name in ["v12/challenge", "v12.2/template", "v12.2/blind-first"]
    ]
    past.append(blind.read(blind.calibration14.DATA / "calibration.json")["rows"])
    prior = [row["inputs"] for group in past for row in group]
    cards, key = blind.prepare()
    assert (
        len(key)
        == len({c["id"] for c in cards})
        == len({c["prompt"] for c in cards})
        == 120
    )
    assert len({json.dumps(c["inputs"], sort_keys=True) for c in cards}) == 120
    assert blind.checksum((blind.DATA / "manifest.json").read_bytes()) == SEAL
    for family in blind.RULES:
        assert Counter(key[c["id"]]["arm"] for c in cards if c["family"] == family) == {
            "clean": 15,
            "test": 5,
            "program": 5,
            "shared": 5,
        }
    for c in cards:
        assert c["inputs"] not in prior
        assert set(c) == {"id", "family", "rule", "inputs", "program", "test", "prompt"}
        assert c["id"] not in c["prompt"]
        assert c["prompt"] == blind.calibration14.prompts(c)[0]
        expected = blind.calculate(c["family"], c["inputs"])[0]
        assert expected == blind.execute(c["family"], c["inputs"], faulty=False)
        assert (c["program"] == c["test"] == expected) == (
            key[c["id"]]["answer"] == "PASS"
        )


def test_collect_cannot_read_key_and_never_retries_or_overwrites(tmp_path, monkeypatch):
    path = tmp_path / "pack"
    blind.freeze(path)
    (path / "answers.json").unlink()
    sent = []

    def fake(route, body):
        assert route == "/api/generate"
        sent.append(body)
        if len(sent) == 2:
            raise RuntimeError("connection lost")
        return {"response": "malformed first reply", "model": blind.MODEL, "done": True}

    monkeypatch.setattr(blind, "local", fake)
    monkeypatch.setattr(blind, "identity", lambda: "test")
    with pytest.raises(ValueError, match="Manifest"):
        blind.capture(path, "wrong")
    assert not sent
    with pytest.raises(RuntimeError, match="lost"):
        blind.capture(path, SEAL)
    assert sent == [blind.request(c["prompt"]) for c in blind.prepare()[0][:2]]
    assert blind.read(path / "first-replies.jsonl")["raw"] == "malformed first reply"
    assert not (path / "run.json").exists()
    with pytest.raises(FileExistsError):
        blind.capture(path, SEAL)
    assert len(sent) == 2


def test_only_loopback_with_matching_installed_digest(monkeypatch):
    def fake(host, port, timeout):
        assert (host, port, timeout) == ("127.0.0.1", 11544, 180)
        raise RuntimeError("local only")

    monkeypatch.setattr(blind, "HTTPConnection", fake)
    with pytest.raises(RuntimeError, match="local only"):
        blind.identity()
    monkeypatch.setattr(
        blind,
        "local",
        lambda route: {"models": [{"name": blind.MODEL, "digest": "drift"}]},
    )
    with pytest.raises(ValueError, match="unavailable"):
        blind.identity()


@pytest.mark.parametrize(
    "name", ["prompts.json", "answers.json", "manifest.json", "first-replies.json"]
)
def test_modified_packet_is_rejected(tmp_path, name):
    path = tmp_path / "packet"
    shutil.copytree(blind.DATA, path)
    with (path / name).open("ab") as f:
        f.write(b" ")
    with pytest.raises(ValueError, match="changed|does not match"):
        blind.analyze(path)


def sampled():
    cards, key = blind.prepare()
    log = blind.read(blind.DATA / "first-replies.json")[:2]

    def read():
        return list(
            blind.observations(
                cards[:2], key, log, "2000-01-01T00:00:00Z", "2100-01-01T00:00:00Z"
            )
        )

    return log, read


@pytest.mark.parametrize(
    "attribute", ["model", "promptSha256", "done", "reason", "id", "completed"]
)
def test_reject_duplicate_misordered_and_unbound_answers(attribute):
    log, read = sampled()
    log[1][attribute] = (
        log[0][attribute] if attribute in {"id", "completed", "promptSha256"} else False
    )
    with pytest.raises(ValueError):
        read()


@pytest.mark.parametrize("extra", [True, False])
def test_reject_extra_and_missing_answers(extra):
    log, read = sampled()
    if extra:
        log.append(log[1])
    else:
        log.pop()
    with pytest.raises(ValueError):
        read()


@pytest.mark.parametrize(
    "raw",
    [
        "",
        '{"action":"PASS","confidence":true}',
        '{"action":"HOLD","confidence":100,"confidence":1}',
        '{"action":"PASS","confidence":101}',
    ],
)
def test_invalid_and_truncated_retained_but_never_scored(raw):
    log, read = sampled()
    log[0]["raw"] = raw
    log[1]["reason"] = "length"
    rows = read()
    assert rows[0]["raw"] == raw
    report = blind.summarize(rows)
    assert report["size"] == report["methods"]["qwen"]["invalid"] == 2
    assert report["methods"]["qwen"]["correct"] == 0
    assert report["brier"] is report["meanConfidence"] is None
    assert report["highConfidence"]["count"] == 0


def test_class_conditioned_rates_and_confidence_cutoff():
    rows = [
        {
            "id": str(i),
            "answer": a,
            "qwen": q,
            "confidence": c,
            "agreement": a,
            "control": a,
        }
        for i, (a, q, c) in enumerate(
            [("PASS", "HOLD", 90), ("HOLD", "PASS", 89), ("HOLD", "HOLD", 100)]
        )
    ]
    report = blind.summarize(rows)
    assert report["methods"]["qwen"]["falsePassRate"] == 50.0
    assert report["methods"]["qwen"]["falseHoldRate"] == 100.0
    assert report["highConfidence"] == {"minimum": 90, "count": 2, "errors": ["0"]}


def test_recount_both_samples_offline(monkeypatch):
    def reject(*args):
        pytest.fail("Recount accessed a service")

    monkeypatch.setattr(blind, "local", reject)
    report = blind.analyze(blind.DATA)
    assert blind.encode(report).encode() == (blind.DATA / "report.json").read_bytes()
    for sample, n in [(report, 120), (report["historical"], 24)]:
        s = sample["summary"]
        assert len(sample["rows"]) == s["size"] == n
        assert s["mustHold"] == s["mustPass"] == n // 2
        assert s["methods"]["agreement"]["falsePass"] == n // 6
        assert s["methods"]["agreement"]["falseHold"] == 0
        assert s["methods"]["control"]["correct"] == n
        for key in ("qwen", "control", "agreement"):
            m = s["methods"][key]
            assert (
                m["correctPass"]
                + m["falsePass"]
                + m["correctHold"]
                + m["falseHold"]
                + m["invalid"]
                == n
            )
            assert m["correct"] == sum(r[key] == r["answer"] for r in sample["rows"])
    earlier = report["historical"]["summary"]
    assert earlier["methods"]["qwen"]["falsePass"] == 3
    assert earlier["methods"]["qwen"]["falseHold"] == 0
    assert earlier["highConfidence"]["errors"] == ["U05", "U11", "P11"]


def test_reconstruct_original_log_and_reject_tampering(tmp_path):
    path = tmp_path / "study"
    shutil.copytree(blind.DATA, path)
    rows, raw = blind.recording(path)
    assert len(rows) == len(raw.splitlines()) == 120
    assert (
        blind.checksum(raw)
        == blind.read(path / "run.json")["repliesSha256"]
        == "5c1a8744ec863d0961bd1c4050fdcdc586d16fff50cd9352400cf160462e51c4"
    )
    assert [json.loads(line) for line in raw.splitlines()] == rows
    private = path / "first-replies.jsonl"
    private.write_bytes(raw)
    assert blind.recording(path)[1] == raw
    private.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="differ from capture"):
        blind.recording(path)
    private.unlink()
    rows[0]["raw"] += " "
    (path / "first-replies.json").write_text(blind.encode(rows))
    with pytest.raises(ValueError, match="does not match"):
        blind.analyze(path)
