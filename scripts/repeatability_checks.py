"""Fast checks for the WebKit observations. No services or browsers required."""

import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts import repeatability as replay


class RepeatabilityChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed = replay.check_file(replay.RECORD)
        # Exercise the same observations under the current collector identity.
        cls.observed["sourceSha256"] = replay.fingerprints()
        replay.check(cls.observed)

    def test_original_navigation_matches_the_preserved_control(self):
        source = (replay.ROOT / replay.INTAKE).read_text()
        old = replay.former_focus(source)
        self.assertEqual(
            old.count("requestAnimationFrame(() => heading.current?.focus())"), 2
        )
        with self.assertRaises(ValueError):
            replay.former_focus(source + "\n")

    def test_reject_partial_duplicates_and_retries(self):
        for journey in ("queue", "intake"):
            for operation in ("drop", "repeat", "replace"):
                data = copy.deepcopy(self.observed)
                rows = data[journey]
                if operation == "drop":
                    rows.pop()
                elif operation == "repeat":
                    rows.append(rows[-1])
                else:
                    rows[-1] = rows[-2]
                with (
                    self.subTest(journey=journey, operation=operation),
                    self.assertRaises(ValueError),
                ):
                    replay.check(data)

    def test_reject_unproven_outcomes_and_missing_controls(self):
        for journey, index, changes in [
            ("intake", 0, {"focus": "repository", "retained": True, "warning": False}),
            ("intake", -1, {"focus": "heading", "retained": False, "warning": None}),
            ("queue", 0, {"status": 503, "matched": False, "restored": False}),
            ("queue", replay.TRIALS, {"clients": 1}),
            ("queue", -1, {"lateResponse": False}),
        ]:
            for field, value in changes.items():
                data = copy.deepcopy(self.observed)
                data[journey][index][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    replay.check(data)

    def test_reject_drift_private_details_and_boolean_substitution(self):
        for section, extra in [
            ("sourceSha256", {replay.INTAKE: "0" * 64}),
            ("queue", {"url": "unwanted metadata"}),
            ("intake", {"retained": 0}),
        ]:
            data = copy.deepcopy(self.observed)
            target = data[section]
            if isinstance(target, list):
                target = target[0]
            target.update(extra)
            with self.subTest(section=section), self.assertRaises(ValueError):
                replay.check(data)

    def encoded_events(self, arm, version="27.2"):
        events = [{"browserVersion": version}]
        for row in self.observed["intake"] + self.observed["queue"]:
            if (row["arm"] == "deferred") != (arm == "deferred"):
                continue
            values = row.copy()
            start = {"arm": values.pop("arm"), "trial": values.pop("trial")}
            events.append({**start, "phase": "navigation", "values": {}})
            events.append({**start, "phase": "complete", "values": values})
        return events + [{"finished": True}]

    def failure_report(self, responses, *, reaped=-9):
        def fake_process(*args, stdin, stdout, stderr, **kwargs):
            self.assertEqual(stdin, subprocess.DEVNULL)
            self.assertEqual(stderr, subprocess.DEVNULL)
            events, outcome = next(responses)
            if isinstance(outcome, OSError):
                raise outcome
            for event in events:
                if isinstance(event, bytes):
                    stdout.write(event)
                else:
                    stdout.write((json.dumps(event) + "\n").encode())
            child = MagicMock(returncode=None)
            child.__enter__.return_value = child

            def wait(timeout=None):
                if timeout is None:
                    child.kill.assert_called_once_with()
                    child.returncode = reaped
                else:
                    self.assertEqual(timeout, 180)
                    if isinstance(outcome, BaseException):
                        raise outcome
                    child.returncode = outcome
                return child.returncode

            child.wait.side_effect = wait
            return child

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            destination = root / "candidate.json"
            with (
                patch.object(replay, "ROOT", root),
                patch.object(
                    replay, "fingerprints", return_value=self.observed["sourceSha256"]
                ),
                patch.object(
                    replay,
                    "build",
                    side_effect=lambda arm, journal: journal.observe(root, {}),
                ),
                patch.object(replay.subprocess, "Popen", side_effect=fake_process),
                patch.object(
                    replay,
                    "monotonic_ns",
                    side_effect=[0, 321_987_654, 1_000_000_000, 181_001_500_000],
                ),
                patch.object(
                    sys, "argv", ["replay", "--run", "--out", str(destination)]
                ),
                self.assertRaises(SystemExit) as stopped,
            ):
                replay.main()
            self.assertFalse(destination.exists())
            (path,) = list((root / ".local/webkit-failures").glob("*.json"))
            self.assertFalse(path.stat().st_mode & 0o077)
            self.assertFalse(path.parent.stat().st_mode & 0o077)
            self.assertIn(path.name, str(stopped.exception))
            self.assertNotIn(temp, str(stopped.exception))
            self.assertNotIn("private", path.read_text() + str(stopped.exception))
            with self.assertRaises(ValueError):
                replay.check_file(path)
            report = json.loads(path.read_text())
            self.assertEqual(report["schema"], "ri-webkit-failure-2")
            self.assertIs(report["passed"], False)
            return report

    def test_do_not_compare_different_browser_versions(self):
        report = self.failure_report(
            iter(
                [
                    (self.encoded_events("deferred", "10.0"), 0),
                    (self.encoded_events("current", "10.1"), 0),
                ]
            )
        )
        self.assertEqual(report["reason"], "browser-version")

    def test_unexpected_trial_preserves_every_observation_and_fails(self):
        first = self.encoded_events("deferred")
        first[2]["values"].update(focus="repository", retained=True, warning=True)
        report = self.failure_report(
            iter([(first, 0), (self.encoded_events("current"), 0)])
        )
        self.assertEqual(report["reason"], "unexpected")
        self.assertEqual(report["build"], "deferred")
        self.assertEqual(set(report["drivers"]), {"deferred", "current"})
        for driver in report["drivers"].values():
            self.assertEqual(driver["exitCode"], 0)
            self.assertEqual(driver["stream"], "finished")
        self.assertEqual(len(report["observations"]), 30)
        failed = report["observations"][0]
        self.assertEqual((failed["state"], failed["trial"]), ("unexpected", 1))
        self.assertEqual(failed["values"], first[2]["values"])

    def test_failed_trial_retains_only_observed_fields(self):
        second = self.encoded_events("current")[:2]
        second.extend(
            [
                {
                    **second[1],
                    "phase": "preview",
                    "values": {"focus": "repository", "retained": True},
                },
                {**second[1], "phase": "failed"},
            ]
        )
        report = self.failure_report(
            iter([(self.encoded_events("deferred"), 0), (second, 1)])
        )
        self.assertEqual(len(report["observations"]), 7)
        partial = report["observations"][-1]
        self.assertEqual(partial["values"], {"focus": "repository", "retained": True})
        self.assertEqual(partial["state"], "failed")
        self.assertEqual(partial["phase"], "preview")
        self.assertEqual(report["drivers"]["deferred"]["elapsedMs"], 321)
        self.assertEqual(
            report["drivers"]["current"],
            {
                "status": "exit",
                "exitCode": 1,
                "signal": None,
                "elapsedMs": 180001,
                "timeoutMs": 180000,
                "stream": "partial",
            },
        )

    def test_driver_exit_code_is_distinct_from_a_signal(self):
        # A shell-style exit code of 137 does not prove SIGKILL.
        for outcome, status, code, sig in [
            (137, "exit", 137, None),
            (-9, "signal", None, 9),
            (-15, "signal", None, 15),
        ]:
            with self.subTest(outcome=outcome):
                report = self.failure_report(
                    iter([(self.encoded_events("deferred"), outcome)])
                )
                self.assertEqual(set(report["drivers"]), {"deferred"})
                self.assertEqual(
                    report["drivers"]["deferred"],
                    {
                        "status": status,
                        "exitCode": code,
                        "signal": sig,
                        "stream": "finished",
                        "elapsedMs": 321,
                        "timeoutMs": 180000,
                    },
                )

    def test_unavailable_driver_has_no_fabricated_exit_or_signal(self):
        report = self.failure_report(iter([([], FileNotFoundError("private"))]))
        driver = report["drivers"]["deferred"]
        self.assertEqual(driver["status"], "launch-failed")
        self.assertEqual(driver["stream"], "empty")
        self.assertIsNone(driver["exitCode"])
        self.assertIsNone(driver["signal"])
        self.assertEqual(report["observations"], [])

    def test_torn_event_does_not_hide_timeout_or_overwrite_reaped_exit(self):
        events = self.encoded_events("deferred")[:2] + [b'{"private":']
        report = self.failure_report(
            iter([(events, subprocess.TimeoutExpired("private", 180))]), reaped=0
        )
        self.assertEqual(report["reason"], "timeout")
        driver = report["drivers"]["deferred"]
        self.assertEqual(driver["status"], "timeout")
        self.assertEqual(driver["stream"], "invalid")
        self.assertEqual(driver["exitCode"], 0)
        self.assertIsNone(driver["signal"])
        self.assertEqual(report["observations"][0]["state"], "partial")

    def test_partial_parallel_group_survives_timeout_and_interrupt(self):
        events = [{"browserVersion": "27.2"}]
        for trial in range(1, 4):
            start = {
                "arm": "parallel",
                "trial": trial,
                "phase": "navigation",
                "values": {},
            }
            events.extend([start, {**start, "phase": "filter"}])
        for outcome, reason in [
            (subprocess.TimeoutExpired("private", 180), "timeout"),
            (KeyboardInterrupt("private"), "interrupted"),
            (0, "browser"),
        ]:
            with self.subTest(reason=reason):
                report = self.failure_report(
                    iter([(self.encoded_events("deferred"), 0), (events, outcome)])
                )
                self.assertEqual(report["reason"], reason)
                driver = report["drivers"]["current"]
                self.assertEqual(driver["status"], "exit" if outcome == 0 else reason)
                self.assertEqual(driver["stream"], "partial")
                self.assertEqual(driver["exitCode"], 0 if outcome == 0 else None)
                self.assertEqual(driver["signal"], None if outcome == 0 else 9)
                self.assertEqual(driver["elapsedMs"], 180001)
                self.assertEqual(
                    [
                        r["trial"]
                        for r in report["observations"]
                        if r["state"] == "partial"
                    ],
                    [1, 2, 3],
                )

    def test_malformed_events_never_copy_private_details(self):
        events = self.encoded_events("deferred")[:2]
        for invalid in [
            {"arm": "private"},
            {"trial": True},
            {"phase": "private"},
            {"values": {"focus": "private"}},
            {"values": {"retained": 1}},
            {"values": {"url": "private"}},
            {"values": {"raw": "private" * 90}},
        ]:
            event = {**events[1], "phase": "preview", **invalid}
            with self.subTest(change=next(iter(invalid))):
                report = self.failure_report(iter([(events + [event], 0)]))
                self.assertEqual(report["drivers"]["deferred"]["stream"], "invalid")
                self.assertEqual(report["observations"][0]["values"], {})
                self.assertEqual(report["observations"][0]["state"], "partial")

    def test_repeated_trial_cannot_replace_first_result(self):
        events = self.encoded_events("deferred")
        journal = replay.Journal()
        with self.assertRaises(ValueError):
            journal.ingest(
                io.BytesIO(
                    b"".join(
                        (json.dumps(row) + "\n").encode()
                        for row in events[:3] + events[1:3]
                    )
                )
            )
        self.assertEqual(len(journal.rows), 1)
        self.assertIs(journal.rows["deferred", 1]["values"]["retained"], False)

    def test_private_records_are_unique_and_refuse_linked_directories(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(replay, "ROOT", Path(temp)),
        ):
            journal = replay.Journal()
            local = Path(temp) / ".local"
            local.symlink_to(temp, target_is_directory=True)
            with self.assertRaises(OSError):
                journal.retain({})
            local.unlink()
            local.mkdir()
            directory = local / "webkit-failures"
            directory.symlink_to(temp, target_is_directory=True)
            with self.assertRaises(OSError):
                journal.retain({})
            directory.unlink()
            first = journal.retain({})
            second = journal.retain({})
            self.assertNotEqual(first, second)
            self.assertEqual(len(list(directory.iterdir())), 2)

    def test_historical_collector_only_accepted_for_exact_archive(self):
        raw = replay.read(replay.RECORD)
        self.assertEqual(replay.digest(raw), replay.ORIGINAL)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "result.json"
            path.write_bytes(raw)
            replay.check_file(path)
            path.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                replay.check_file(path)
            path.write_text(json.dumps(self.observed))
            replay.check_file(path)
            with patch.object(replay, "RECORD", path), self.assertRaises(ValueError):
                replay.check_file(path)


if __name__ == "__main__":
    unittest.main()
