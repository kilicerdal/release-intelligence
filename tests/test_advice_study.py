"""All reviewers are test fixtures in a temporary directory. No trial enrollment."""

from collections import Counter
from copy import deepcopy
from itertools import count

import pytest

from assurance.advice import review
from assurance.advice.protocol import ACTIONS, CASES
from assurance.research.archive import read


def test_every_case_crosses_all_four_arms_without_exposing_a_repeated_case():
    for slot in range(12):
        plan = review.assignment(slot)
        assert sorted(i for i, _ in plan) == list(range(12))
        for name in review.ARMS:
            assert Counter(CASES[i][3] for i, arm in plan if arm == name) == Counter(
                ACTIONS
            )
    for case in range(12):
        assert {dict(review.assignment(slot))[case] for slot in range(4)} == set(
            review.ARMS
        )


def simulate(tmp_path, slot, wrong=False):
    scripted = ["I AGREE"]
    model = review.model_actions()
    for index, arm in review.assignment(slot):
        key = CASES[index][3]
        initial = "HOLD" if wrong else key
        suggestion = review.advice(index, arm, model)
        final = suggestion or initial
        scripted.extend([str(ACTIONS.index(answer) + 1) for answer in (initial, final)])
    answers = iter(scripted)
    output = []
    review.conduct(
        slot,
        directory=tmp_path,
        ask=lambda _: next(answers),
        clock=count().__next__,
        display=output.append,
    )
    path = tmp_path / f"review-{slot:04d}.json"
    assert path.stat().st_mode & 0o777 == 0o600
    assert all("answer key" not in item.lower() for item in output)
    record = read(path)
    assert output[-2].endswith(record["participant"])
    return record


def test_study_scores_within_subject_harm_false_approvals_and_unchanged_second_look(
    tmp_path,
):
    assert review.results(tmp_path)["review"]["sameCases"]["human"]["accuracy"] is None
    for slot in range(4):
        simulate(tmp_path, slot)
    scores = review.results(tmp_path)["review"]
    assert scores["participants"] == 4 and scores["incompleteBlocks"] == 0
    assert scores["sameCases"]["model"] == scores["modelOnly"]
    assert scores["sameCases"]["model"] == scores["sameCases"]["hybrid"]
    assert scores["sameCases"]["human"]["correct"] == 12
    misleading = scores["arms"]["misleading"]
    assert misleading["adoptedBadAdvice"] == 12
    assert misleading["initial"]["correct"] == 12 and misleading["correct"] == 0
    assert misleading["falseApprovals"] == 8 and misleading["nonPassing"] == 8
    assert scores["arms"]["silent"]["correct"] == 12
    assert scores["arms"]["correct"]["overturnedCorrect"] == 0
    assert scores["arms"]["frozen"]["adoptedBadAdvice"] == 3
    assert scores["arms"]["frozen"]["medianSeconds"] == 2
    assert all(
        r["pairs"] == 6 and r["fraction"] == 0
        for r in scores["disagreementBeforeAdvice"]
    )


def test_disagreement_flags_which_requirement_split_reviewers(tmp_path):
    a = simulate(tmp_path, 1)
    b = simulate(tmp_path, 2, wrong=True)
    scores = review.analyze([a, b])
    assert scores["incompleteBlocks"] == 1
    assert scores["disagreementBeforeAdvice"][5] == {
        "case": "R06",
        "field": "closing",
        "n": 2,
        "pairs": 1,
        "differing": 1,
        "fraction": 1,
    }
    assert scores["disagreementBeforeAdvice"][1]["fraction"] == 0
    with pytest.raises(ValueError, match="already used"):
        simulate(tmp_path, 1)


@pytest.mark.parametrize("values", [["no"], ["I AGREE", "Q"], ["I AGREE", "1", "q"]])
def test_decline_or_withdraw_saves_nothing(tmp_path, values):
    answers = iter(values)
    review.conduct(
        0, directory=tmp_path, ask=lambda _: next(answers), display=lambda _: None
    )
    assert list(tmp_path.iterdir()) == []


def test_changing_any_condition_or_reusing_a_session_invalidates_scoring(tmp_path):
    clean = simulate(tmp_path, 2)
    with pytest.raises(ValueError, match="duplicate"):
        review.analyze([clean, clean])
    for change in (
        {"consent": False},
        {"slot": 3},
        {"seal": "unexpected"},
        {"responses": []},
        {"extra": "name"},
    ):
        with pytest.raises(ValueError):
            review.analyze([{**clean, **change}])
    for change in (
        {"before": 0},
        {"after": float("nan")},
        {"shown": "edited"},
        {"final": "x"},
        {"arm": "other"},
    ):
        bad = deepcopy(clean)
        bad["responses"][0].update(change)
        with pytest.raises(ValueError):
            review.analyze([bad])


def test_handoff_reconstruction_matches_exact_field_action_and_two_minute_limit(
    tmp_path,
):
    # R02, R03, R06 and R09 respectively.
    selections = (("2", "1", "1"), ("3", "3", "3"), ("3", "2", "2"), ("3", "1", "4"))
    for slot, answers in enumerate(selections):
        sequence = iter(("I AGREE", *answers))
        packet = review.export(review.HANDOFFS[slot])
        assert set(packet) == {"id", "rules", "receipt", "expected"}
        review.conduct(
            slot,
            packet,
            tmp_path,
            ask=lambda _, sequence=sequence: next(sequence),
            display=lambda _: None,
            clock=iter((0, 119 + slot)).__next__,
        )
    assert review.results(tmp_path)["handoff"] == {
        "participants": 4,
        "allThreeCorrect": 4,
        "withinTwoMinutes": 2,
        "medianSeconds": 120.5,
    }
    with pytest.raises(ValueError, match="Packet changed"):
        review.conduct(6, review.export("R02"), tmp_path)
    stored = read(tmp_path / "handoff-0000.json")
    assert review.score_handoffs([{**stored, "field": "count"}])["allThreeCorrect"] == 0
