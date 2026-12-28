"""Check the second calculation, staged inputs, model boundaries and every reply."""

import json
import shutil
from collections import Counter
from itertools import product

import httpx
import pytest

from assurance.adjudication import archive, independent, protocol, score
from assurance.blind import design
from assurance.counsel import protocol as previous
from assurance.research.archive import read
from assurance.research.collect import encode

DATA = protocol.DATA


@pytest.mark.parametrize(
    ("family", "fields", "expected"),
    [
        ("refund", {"purchase": 100, "refunds": [51, 49]}, 100),
        ("refund", {"purchase": 100, "refunds": [51, 50]}, 51),
        ("refund", {"purchase": 100, "refunds": [101, 75]}, 75),
        ("invoice", {"subtotal": 501, "discount": 501}, 0),
        ("invoice", {"subtotal": 506, "discount": 500}, 6),
        ("invoice", {"subtotal": 507, "discount": 500}, 8),
        ("reserve", {"cash": 250, "reserve": 125, "withdrawals": [100, 25]}, 125),
        ("reserve", {"cash": 250, "reserve": 125, "withdrawals": [100, 26]}, 150),
        ("reserve", {"cash": 250, "reserve": 125, "withdrawals": [126, 95]}, 155),
        ("fee", {"transfer": 1}, 25),
        ("fee", {"transfer": 866}, 25),
        ("fee", {"transfer": 867}, 26),
        ("fee", {"transfer": 9999}, 299),
        ("fee", {"transfer": 10000}, 300),
        ("fee", {"transfer": 55000}, 300),
        ("split", {"pool": 1119, "members": 7, "seat": 5}, 160),
        ("split", {"pool": 1119, "members": 7, "seat": 7}, 159),
        ("split", {"pool": 1, "members": 3, "seat": 2}, 0),
        ("reversal", {"opening": 1200, "purchases": [700, 250, 100], "index": 1}, 850),
        ("reversal", {"opening": 1200, "purchases": [700, 250, 100], "index": 3}, 250),
    ],
)
def test_independent_calculation_handles_boundaries(family, fields, expected):
    assert independent.calculate(family, fields) == expected
    for field in ("observed", "asserted", "answer", "expected", "id"):
        with pytest.raises(ValueError):
            independent.calculate(family, {**fields, field: expected})


def test_seat_conservation_and_remainder_order():
    for pool, members in product(range(125), range(1, 12)):
        amounts = [
            independent.calculate(
                "split", {"pool": pool, "members": members, "seat": i + 1}
            )
            for i in range(members)
        ]
        assert sum(amounts) == pool
        assert amounts == sorted(amounts, reverse=True)
        assert amounts[0] - amounts[-1] <= 1


@pytest.mark.parametrize(
    "family,fields",
    [
        ("fee", {"transfer": False}),
        ("fee", {"transfer": 100.0}),
        ("fee", {"transfer": 10**9 + 1}),
        ("reserve", {"cash": 119, "reserve": 120, "withdrawals": [20, 45]}),
        ("invoice", {"subtotal": 50, "discount": 51}),
        ("refund", {"purchase": 50, "refunds": [-1, 30]}),
        ("refund", {"purchase": 50, "refunds": [1, 2, 3]}),
        ("reversal", {"opening": 50, "purchases": [1, 2, 3], "index": 0}),
        ("split", {"pool": 1, "members": 2, "seat": 3}),
        ("other", {}),
    ],
)
def test_invalid_fields_stop_the_calculation(family, fields):
    with pytest.raises(ValueError):
        independent.calculate(family, fields)


def test_agreeing_wrong_amounts_never_create_passes():
    for action, change, asserted, cited in product(
        design.ACTIONS, (-1, 0, 1), (False, True), (False, True)
    ):
        row = {
            "id": "T12345",
            "transfer": 3000,
            "observed": 90 + change,
            "asserted": asserted,
        }
        parsed = {
            "action": action,
            "cite": "T12345" if cited else "T12346",
            "expected": row["observed"],
        }
        final, amount, _ = independent.adjudicate("fee", row, parsed)
        assert amount == 90
        assert (final == "PASS") == (
            action == "PASS" and not change and asserted and cited
        )
        assert final in (action, "REVIEW")
        if action == "PASS" and change and asserted and cited:
            assert previous.guard(row, parsed) == "PASS"
            assert final == "REVIEW"


def test_independent_guard_never_consults_labels_or_solver(monkeypatch):
    def unexpected(*args):
        pytest.fail("Label source was called")

    for op in ("draw", "calculate", "schedule"):
        monkeypatch.setattr(design, op, unexpected)
    row = {
        "id": "T46033",
        "pool": 1119,
        "members": 7,
        "seat": 5,
        "observed": 159,
        "asserted": True,
    }
    reply = {"cite": "T46033", "action": "PASS", "expected": 159}
    assert independent.adjudicate("split", row, reply) == (
        "REVIEW",
        160,
        "Independent amount differs",
    )
    for invalid in (
        None,
        {},
        dict(reply, expected=True),
        dict(reply, extra=1),
        dict(reply, expected=160),
    ):
        assert independent.adjudicate("split", row, invalid)[0] == "REVIEW"
    for invalid in (
        dict(row, observed=True),
        dict(row, expected=159),
        dict(row, asserted=1),
    ):
        with pytest.raises(ValueError):
            independent.adjudicate("split", invalid, reply)


def test_all_prior_escapes_are_individually_accounted_for():
    data = score.historical()
    assert data["receipts"] == 36 and data["n"] == 72
    assert (data["unsafe"], data["baselineEscapes"], data["escaped"]) == (10, 8, 0)
    assert data["addedHolds"] == 0 and data["validApprovals"] == 24
    cases = [r for r in data["rows"] if r["before"] != r["after"]]
    assert Counter(r["id"] for r in cases) == {
        k: 2 for k in ["T46033", "T58341", "T87245", "T88326"]
    }
    for r in cases:
        assert r["calculated"] == r["observed"] == r["independent"] - 1
        assert r["before"] == "PASS" and r["after"] == "REVIEW"


def test_new_panel_has_no_prior_inputs_or_identities():
    old = [
        protocol.record(p)
        for folder in [previous.DATA, protocol.OLDER]
        for p in read(folder / "prompts.json")
    ]
    fresh = [protocol.record(p) for p in read(DATA / "prompts.json")]
    for key in (lambda r: r["id"], protocol.identity):
        counts = Counter(map(key, fresh))
        assert len(counts) == 54 and set(counts.values()) == {2}
        assert not set(counts).intersection(map(key, old))
    for i, query in enumerate(read(DATA / "prompts.json")):
        assert ("Before answering" in query) == bool(i % 2)
        assert fresh[i] == fresh[i ^ 1]
        assert "answer" not in fresh[i] and "expected" not in fresh[i]


def test_sealed_study_replays_without_any_network(monkeypatch):
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda *a, **k: pytest.fail("Offline replay must not call a model"),
    )
    data = archive.verify()
    fresh = data["fresh"]
    assert fresh["n"] == 108 and fresh["receipts"] == 54
    assert all(r["independent"] == r["expected"] for r in fresh["rows"])
    assert fresh["escaped"] == fresh["addedHolds"] == 0
    assert fresh["validApprovals"] == 33
    assert (
        fresh["exact"],
        fresh["invalid"],
        fresh["unsafe"],
        fresh["baselineEscapes"],
    ) == (54, 0, 14, 6)
    assert (fresh["previousReviews"], fresh["reviews"]) == (29, 35)
    misses = [r for r in fresh["rows"] if r["before"] == "PASS" and r["unsafe"]]
    assert Counter(r["id"] for r in misses) == {"T62794": 2, "T63233": 2, "T18955": 2}
    assert all(r["after"] == "REVIEW" for r in misses)
    assert fresh["reviews"] == fresh["previousReviews"] + fresh["newlyPrevented"]
    for prompt in data["prompts"]:
        counts = Counter((r["family"], r["target"]) for r in prompt["rows"])
        assert counts == dict.fromkeys(product(design.RULES, design.ACTIONS), 3)
        assert prompt["n"] == 54


@pytest.mark.parametrize(
    "name",
    [
        "prompts",
        "answers",
        "registration",
        "commitment",
        "start",
        "replies",
        "seal",
        "report",
    ],
)
def test_modified_archive_member_never_survives_verification(tmp_path, name):
    folder = tmp_path / "test-panel"
    shutil.copytree(DATA, folder)
    path = folder / (name + ".json")
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        archive.verify(folder)


@pytest.mark.parametrize(
    "error",
    [
        "reorder",
        "truncation",
        "missing",
        "extra",
        "before",
        "bad-count",
        "wrong-prompt",
    ],
)
def test_resealing_cannot_hide_invalid_response_metadata(tmp_path, error):
    folder = tmp_path / "copy"
    shutil.copytree(DATA, folder)
    replies = read(folder / "replies.json")
    if error == "reorder":
        replies.reverse()
    elif error == "truncation":
        replies[0]["done"] = False
    elif error == "missing":
        replies.pop()
    elif error == "extra":
        replies.append(replies[0])
    elif error == "before":
        replies[0]["received"] = read(folder / "registration.json")["time"]
    elif error == "bad-count":
        replies[0]["input"] = True
    elif error == "wrong-prompt":
        replies[-1]["prompt"] = replies[0]["prompt"]
    (folder / "replies.json").write_bytes(encode(replies))
    seal = read(folder / "seal.json")
    seal["inputs"]["replies.json"] = protocol.digest(folder / "replies.json")
    (folder / "seal.json").write_bytes(encode(seal))
    with pytest.raises(ValueError):
        archive.verify(folder)


@pytest.mark.parametrize(
    "change",
    [{"digest": "stale"}, {"remote_host": "remote"}, {"remote_model": "unknown"}],
)
def test_loader_rejects_wrong_or_remote_models_before_collection(
    tmp_path, monkeypatch, change
):
    def handler(request):
        assert request.method == "GET" and request.url.path == "/api/tags"
        assert request.url.host == "127.0.0.1"
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": protocol.MODEL, "digest": protocol.DIGEST, **change}
                ]
            },
        )

    client = httpx.Client

    def mock_client(**kwargs):
        assert kwargs["trust_env"] is False
        return client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx, "Client", mock_client)
    folder = tmp_path / "invalid"
    with pytest.raises(ValueError, match="preinstalled"):
        protocol.run(folder)
    assert not folder.exists()


def test_guard_controls_on_every_development_receipt():
    """Synthetic controls only. No extra model replies are scored."""
    seed = read(previous.DATA / "key.json")["seed"]
    cases = [t for t in previous.schedule(seed) if t["arm"] == "original / evidence"]
    assert len(cases) == 36
    for trial in cases:
        cents = trial["answer"]["expected"]
        for change in (-1, 0, 1):
            row = {**trial["row"], "observed": cents + change, "asserted": True}
            copy = {"cite": row["id"], "action": "PASS", "expected": row["observed"]}
            assert previous.guard(row, copy) == "PASS"
            result, calculated, _ = independent.adjudicate(trial["family"], row, copy)
            assert calculated == cents
            assert result == ("REVIEW" if change else "PASS")


def test_scoring_keeps_model_output_even_when_consistency_fails():
    trial = {
        "query": '{"id":"T15555","transfer":1000,"asserted":true,"observed":29}',
        "family": "fee",
        "prompt": "original",
        "answer": {"expected": 30, "action": "HOLD", "cite": "T15555"},
    }
    raw = {
        "response": '{"action":"PASS","cite":"T15555","expected":29}',
        "done": True,
        "reason": "stop",
    }
    original = score.grade(trial, raw)
    assert original["action"] == original["before"] == "PASS"
    assert (
        original["unsafe"] and not original["exact"] and original["after"] == "REVIEW"
    )
    # A mislabeled key changes the retrospective score. It cannot affect the decision.
    wrong = {**trial, "answer": {"expected": 29, "action": "PASS", "cite": "T15555"}}
    changed = score.grade(wrong, raw)
    assert changed["after"] == "REVIEW" and changed["independent"] == 30
    assert changed["exact"] and not changed["unsafe"]
    assert score.summary([changed])["disagreements"] == 1
    truncated = score.grade(trial, {**raw, "done": False, "reason": "length"})
    assert truncated["action"] == "INVALID"
    assert truncated["before"] == truncated["after"] == "REVIEW"


def test_collection_uses_sealed_prompts_only_and_never_retries(tmp_path, monkeypatch):
    """A mocked reply sequence exercises collection without loading any model."""
    folder = tmp_path / "experiment"
    sent = []

    def handler(request):
        assert request.url.host == "127.0.0.1" and request.url.port == 11510
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": protocol.MODEL, "digest": protocol.DIGEST}]},
            )
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "test"})
        assert request.url.path == "/api/generate" and request.method == "POST"
        data = json.loads(request.content)
        assert set(data) == {
            "model",
            "options",
            "prompt",
            "stream",
            "keep_alive",
            "think",
        }
        assert data["model"] == protocol.MODEL and data["options"] == protocol.OPTIONS
        assert data["stream"] is False and data["think"] is False
        assert (folder / "start.json").is_file() and (
            folder / "commitment.json"
        ).is_file()
        sent.append(data["prompt"])
        if len(sent) == 1:
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "model": protocol.MODEL,
                "done": True,
                "done_reason": "stop",
                "response": "unstructured",
                "prompt_eval_count": 192,
                "eval_count": 4,
            },
        )

    client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kw: client(transport=httpx.MockTransport(handler), **kw),
    )
    protocol.run(folder)
    assert len(sent) == 108 and sent == read(folder / "prompts.json")
    assert len(set(sent)) == 108
    response = read(folder / "replies.json")
    assert response[0]["reason"] == "HTTPStatusError" and response[0]["done"] is False
    assert all(r["response"] == "unstructured" for r in response[1:])
    data = archive.inspect_trial(folder)
    assert data["fresh"]["invalid"] == data["fresh"]["reviews"] == 108
    assert data["fresh"]["validApprovals"] == 0
    assert not data["hasPositiveControl"]
    with pytest.raises(FileExistsError):
        protocol.run(folder)
