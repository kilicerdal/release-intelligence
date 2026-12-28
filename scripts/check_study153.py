"""Run offline AI regression checks without generating or claiming provider results."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts import blind153 as trial
from scripts import study153
from scripts.browser_profile import firefox_environment


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.receipts = study153.verify()

    def test_recorded_disagreement(self):
        rain = self.data["rain"]
        self.assertEqual([c["id"] for c in rain["cases"] if c["split"]], [7])
        self.assertEqual([p["score"] for p in rain["participants"]], [0, 7, 8, 8, 8, 8])
        self.assertEqual(
            [p["answers"][6] for p in rain["participants"]],
            [None, "C", "SAFE", "SAFE", "SAFE", "SAFE"],
        )
        self.assertEqual(rain["expected"], rain["cases"][6]["results"])
        self.assertEqual(rain["expected"]["C"], [66, 2])
        self.assertEqual(rain["cases"][6]["accepted"], ["SAFE"])

    def test_error_examples_are_separate_observations(self):
        paired = self.data["paired"]
        self.assertEqual(paired["n"], 144)
        self.assertEqual(paired["missing"]["count"], 42)
        self.assertIsNone(paired["missing"]["asserted"])
        self.assertEqual(paired["unsupported"]["count"], 2)
        self.assertIs(paired["unsupported"]["asserted"], False)
        self.assertEqual(paired["arithmetic"]["count"], 53)
        self.assertNotEqual(
            paired["arithmetic"]["calculated"], paired["arithmetic"]["expected"]
        )

    def test_confidence_and_paired_difference(self):
        rows = self.receipts["rows"]
        cards = study153.blind144.read(study153.blind144.DATA / "prompts.json")
        self.assertEqual([r["id"] for r in rows], [r["id"] for r in cards])
        self.assertEqual(
            Counter((r["confidence"], r["qwen"] == r["answer"]) for r in rows),
            {(95, True): 29, (100, True): 73, (100, False): 18},
        )
        gains = [
            c["family"]
            for c, r in zip(cards, rows, strict=True)
            if r["qwen"] == r["answer"] != r["agreement"]
        ]
        self.assertEqual(gains, ["Parking", "Parking"])
        self.assertFalse(any(r["qwen"] != r["answer"] == r["agreement"] for r in rows))
        self.assertTrue(
            all(r["arm"] == "shared" for r in rows if r["qwen"] != r["answer"])
        )


class FreshBlind(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.parent = Path(area.name)
        self.root = self.parent / "panel"
        self.seal = trial.prepare(self.root, ["human"])
        self.prompt = self.root / "outbox/prompt.txt"
        self.private = self.root / "private/key.json"
        self.reply = self.parent / "answer.txt"
        self.cards = json.loads(self.prompt.read_text().splitlines()[-1])["receipts"]
        self.template = {
            "trial": json.loads((self.root / "manifest.json").read_text())["trial"],
            "answers": [
                {"id": c["id"], "action": "PASS", "confidence": 100} for c in self.cards
            ],
        }
        self.reply.write_bytes(trial.encode(self.template))

    def capture(self):
        return {"human": trial.record(self.root, self.seal, "human", self.reply)}

    def test_fresh_selection_and_balance(self):
        self.assertNotEqual(self.seal, trial.prepare(self.parent / "next", ["human"]))
        self.assertNotEqual(
            self.prompt.read_bytes(),
            (self.parent / "next/outbox/prompt.txt").read_bytes(),
        )
        self.assertEqual(len({c["id"] for c in self.cards}), 24)
        secret = json.loads(self.private.read_text())
        self.assertEqual(
            Counter(row["arm"] for row in secret["key"].values()),
            {"clean": 12, "program": 4, "test": 4, "shared": 4},
        )
        self.assertNotIn(secret["seed"], self.prompt.read_text())
        self.assertTrue(
            all(
                set(c) == {"id", "family", "inputs", "test", "program"}
                for c in self.cards
            )
        )
        self.assertEqual([self.prompt], list(self.prompt.parent.iterdir()))

    def test_first_reply_without_reading_the_key(self):
        saved = self.private.read_bytes()
        self.private.unlink()
        receipts = self.capture()
        with self.assertRaises(FileExistsError):
            self.capture()
        with self.assertRaises(ValueError):
            trial.score(self.root, self.seal, receipts)
        self.private.write_bytes(saved)
        result = trial.score(self.root, self.seal, receipts)
        self.assertEqual(result["methods"]["human"]["correct"], 12)
        self.assertEqual(result["methods"]["human"]["falsePass"], 12)
        self.assertEqual(result["methods"]["human"]["brier"], 0.5)
        self.assertEqual(result["methods"]["agreement"]["correct"], 20)
        self.assertEqual(result["methods"]["rule"]["correct"], 24)

    def test_no_partial_or_undeclared_participant(self):
        with self.assertRaises(ValueError):
            trial.score(self.root, self.seal, {})
        with self.assertRaises(ValueError):
            trial.record(self.root, self.seal, "claude", self.reply)
        with self.assertRaises(ValueError):
            trial.prepare(self.parent / "next", ["human", "human"])
        with self.assertRaises(FileExistsError):
            trial.prepare(self.root, ["human"])
        self.reply.write_bytes(b"X" * (trial.LIMIT + 1))
        with self.assertRaises(ValueError):
            self.capture()

    def test_tamper_rejected(self):
        with self.assertRaises(ValueError):
            trial.record(self.root, "invalid", "human", self.reply)
        receipts = self.capture()
        for file in [
            self.private,
            self.prompt,
            self.root / "responses/human.txt",
            self.root / "manifest.json",
        ]:
            original = file.read_bytes()
            file.write_bytes(original + b" ")
            with self.subTest(file=file.name), self.assertRaises(ValueError):
                trial.score(self.root, self.seal, receipts)
            file.write_bytes(original)
        with self.assertRaises(ValueError):
            trial.score(self.root, self.seal, {"human": "0" * 64})

    def test_malformed_envelopes_are_unscored(self):
        packet = trial.encode(self.template)
        self.reply.write_bytes(b"```json\n" + packet + b"```")
        result = trial.score(self.root, self.seal, self.capture())
        self.assertEqual(
            result["methods"]["human"],
            {"valid": False, "correct": 0, "invalid": 24, "brier": None},
        )
        self.assertTrue(all(not row["split"] for row in result["results"]))
        for bad in [
            b"{}",
            b"null",
            b"\xff",
            packet.replace(b'"confidence": 100', b'"confidence": true'),
            packet.replace(b'"confidence": 100', b'"confidence": 101'),
            packet.replace(b'"trial":', b'"trial":"x","trial":'),
            packet.replace(b"PASS", b"approve"),
            packet.replace(b"receipt-", b"other-"),
            trial.encode({**self.template, "answers": self.template["answers"][::-1]}),
        ]:
            self.assertIsNone(trial.parse(bad, self.template["trial"], self.cards))

    def test_disagreement_requires_two_valid_votes(self):
        # Controlled parser fixtures, discarded immediately and never published as replies.
        directory = self.parent / "pair"
        digest = trial.prepare(directory, ["qwen", "human"])
        meta = json.loads((directory / "manifest.json").read_text())
        cards = json.loads(
            (directory / "outbox/prompt.txt").read_text().splitlines()[-1]
        )["receipts"]
        receipts = {}
        for participant, answer in [("qwen", "PASS"), ("human", "HOLD")]:
            self.reply.write_bytes(
                trial.encode(
                    {
                        "trial": meta["trial"],
                        "answers": [
                            {"id": c["id"], "action": answer, "confidence": 50}
                            for c in cards
                        ],
                    }
                )
            )
            receipts[participant] = trial.record(
                directory, digest, participant, self.reply
            )
        result = trial.score(directory, digest, receipts)
        self.assertTrue(all(row["split"] for row in result["results"]))


if __name__ == "__main__":
    if sys.argv[1:] == ["--browsers"]:
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, **firefox_environment(Path(tmp).resolve())}
            subprocess.run(["node", "scripts/study153.cjs"], check=True, env=env)
    else:
        unittest.main()
