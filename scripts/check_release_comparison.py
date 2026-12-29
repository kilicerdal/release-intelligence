"""Offline controls for case churn, release identity and measurement provenance."""

import io
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import release_comparison as compare
from scripts.check_executions import Mismatch, canonical, digest, parse, read


def package(folder, tag, *, coverage=None, changed=None):
    """Construct an isolated archive fixture with a real full-run inventory."""
    prefix = compare.PREFIX + tag
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr(prefix + "/README.md", "A local comparison fixture")
        if coverage is not None:
            data = parse(coverage)
            for name in sorted({**data["sourceFiles"], **data["testFiles"]}):
                content = read(compare.ROOT / name)
                if name == changed:
                    content += b"# changed\n"
                archive.writestr(prefix + "/" + name, content)
    full = parse(compare.historical("verification.json"))["full"]
    run = parse(compare.historical("executions.json"))["runs"]["full"]
    quick = {"pytest": run["pytest"]}
    summary = canonical(
        {
            "schema": "ri-verification-1",
            "scope": "isolated fixture",
            "archive_sha256": digest(stream.getvalue()),
            "runs": {
                "full": full,
                "quick": {
                    "passed": full["suites"]["pytest"]["passed"],
                    "suites": {"pytest": full["suites"]["pytest"]},
                },
            },
        }
    )
    files = {
        prefix + ".html": b"<p>Fixture</p>",
        prefix + ".zip": stream.getvalue(),
        "Archive-results.json": summary,
        "Cases.json": canonical(
            {
                "schema": "ri-execution-cases-1",
                "summary_sha256": digest(summary),
                "runs": {"full": run, "quick": quick},
            }
        ),
    }
    if coverage is not None:
        files["Coverage.json"] = coverage
    for name, raw in files.items():
        (folder / name).write_bytes(raw)
    (folder / "SHA256SUMS").write_text(
        "".join(f"{digest(raw)}  {name}\n" for name, raw in sorted(files.items()))
    )


class ComparisonChecks(unittest.TestCase):
    def test_current_evidence(self):
        report = compare.compare(compare.baseline(), compare.candidate())
        self.assertEqual(compare.markdown(), compare.markdown(report))
        self.assertEqual(
            read(compare.ROOT / "evaluation/v16.0/comparison.md"),
            compare.markdown().encode("utf-8"),
            "Regenerate the stored release comparison from the reviewed records.",
        )
        self.assertTrue(report["coverage"]["matched"])
        for metric in ("lines", "branches"):
            self.assertIsNotNone(report["coverage"][metric]["percentage_points"])
            self.assertGreater(report["coverage"][metric]["before"]["executable"], 0)
        self.assertIn("retrospectively", compare.markdown(report))
        self.assertEqual(report["before"]["tag"], "v15.0.0")
        self.assertEqual(report["after"]["source"], "candidate snapshot")
        self.assertEqual(report["checks"]["passed"]["before"], 2871)
        self.assertEqual(
            report["metrics"]["bytes"]["after"],
            (compare.ROOT / "demo/interactive/index.html").stat().st_size,
        )
        self.assertEqual(
            sum(row["after"] for row in report["cases"].values()),
            report["checks"]["passed"]["after"],
        )
        self.assertEqual(report["release_guide_ids"], {"added": 7, "retired": 7})

    def test_equal_counts_do_not_hide_a_changed_execution_or_stage(self):
        old = compare.baseline()
        new = deepcopy(old)
        new["tag"] = "v16.0.0"
        original = min(new["ids"]["java"])
        new["ids"]["java"].remove(original)
        new["ids"]["java"].add("0" * 64)
        new["stages"].remove("lint")
        new["stages"].add("new-stage")
        report = compare.compare(old, new)
        self.assertEqual(report["checks"]["passed"]["delta"], 0)
        self.assertEqual(report["cases"]["java"]["added"], ["0" * 64])
        self.assertEqual(report["cases"]["java"]["retired"], [original])
        self.assertEqual(report["stages"]["added"], ["new-stage"])
        self.assertEqual(report["stages"]["retired"], ["lint"])
        self.assertIn("Stages added · new-stage", compare.markdown(report))

    def test_measurement_reconciliation(self):
        raw = compare.historical("performance.json")
        with self.assertRaises(Mismatch):
            compare.performance(raw, "0" * 64)
        for path in [
            ("measurements", "readyP75Ms"),
            ("measurements", "interactionP95Ms"),
            ("measurements", "heapGrowthBytes"),
            ("measurements", "bytes"),
        ]:
            data = parse(raw)
            data[path[0]][path[1]] += 1
            with self.subTest(key=path[1]), self.assertRaises(Mismatch):
                compare.performance(canonical(data), compare.V15_HTML, 1460412)
        for invalid in [[], [1] * 4, [True] * 5, [1, 2, -3, 4, 5]]:
            data = parse(raw)
            data["ready"] = invalid
            with self.assertRaises(Mismatch):
                compare.performance(canonical(data), compare.V15_HTML)

    def test_different_environments_hide_timing_changes(self):
        for field, value in (
            ("browser", "100.1"),
            ("platform", "linux"),
            ("viewport", {"width": 800, "height": 720}),
        ):
            old = compare.baseline()
            new = deepcopy(old)
            new["tag"] = "v17.0.0"
            new["environment"][field] = value
            report = compare.compare(old, new)
            self.assertFalse(report["same_lab_profile"])
            self.assertIsNone(report["metrics"]["readyP75Ms"]["delta"])
            self.assertIsNone(report["metrics"]["retainedHeapBytes"]["delta"])
            self.assertEqual(report["metrics"]["bytes"]["delta"], 0)

    def test_two_release_directories_without_timing_data(self):
        with tempfile.TemporaryDirectory() as directory:
            folders = [Path(directory) / name for name in ("first", "second")]
            for index, folder in enumerate(folders):
                folder.mkdir()
                package(folder, f"v{index + 17}.0.0")
            snapshots = [compare.assets(folder) for folder in folders]
            result = compare.compare(*snapshots)
            self.assertEqual(result["checks"]["passed"]["delta"], 0)
            self.assertIsNone(result["metrics"]["readyP75Ms"]["after"])
            self.assertIn("Timing comparison unavailable", compare.markdown(result))
            self.assertIn("Coverage change unavailable", compare.markdown(result))
            self.assertIsNone(result["coverage"]["lines"]["before"])
            self.assertIsNone(result["coverage"]["branches"]["percentage_points"])
            with self.assertRaises(Mismatch):
                compare.compare(snapshots[0], snapshots[0])

    def test_changed_manifest_archive_inventory_and_html(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            package(folder, "v17.0.0")
            for path in folder.iterdir():
                body = read(path)
                path.write_bytes(body + b"invalid")
                with self.subTest(name=path.name), self.assertRaises(Mismatch):
                    compare.assets(folder)
                path.write_bytes(body)
            manifest = folder / "SHA256SUMS"
            manifest.write_bytes(read(manifest) * 2)
            with self.assertRaises(Mismatch):
                compare.assets(folder)
            package(folder, "v17.0.0")
            with manifest.open("a") as out:
                out.write("0" * 64 + "  Performance.json\n")
            with self.assertRaises(Mismatch):
                compare.assets(folder)

    def test_performance_attachment_must_describe_the_supplied_html(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            package(folder, "v16.0.0")
            demo = folder / "Release-Intelligence-v16.0.0.html"
            timing = folder / "Performance.json"
            demo.write_bytes(read(compare.ROOT / "demo/interactive/index.html"))
            timing.write_bytes(read(compare.ROOT / "evaluation/v16.0/performance.json"))
            manifest = folder / "SHA256SUMS"

            def record_files():
                manifest.write_text(
                    "".join(
                        f"{digest(read(path))}  {path.name}\n"
                        for path in sorted(folder.iterdir())
                        if path != manifest
                    )
                )

            record_files()
            self.assertEqual(
                compare.assets(folder)["metrics"], compare.candidate()["metrics"]
            )
            timing.write_bytes(compare.historical("performance.json"))
            record_files()
            with self.assertRaisesRegex(Mismatch, "another demo"):
                compare.assets(folder)

    def test_verified_coverage_is_bound_to_zip_source_and_tests(self):
        raw = read(compare.ROOT / "evaluation/v16.0/coverage.json")
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            package(folder, "v16.0.0", coverage=raw)
            current = compare.assets(folder)
            self.assertEqual(current["coverage"], compare.candidate()["coverage"])
            for part in ("sourceFiles", "testFiles"):
                path = next(iter(parse(raw)[part]))
                with (
                    self.subTest(part=part),
                    self.assertRaisesRegex(Mismatch, "contents changed"),
                ):
                    package(folder, "v16.0.0", coverage=raw, changed=path)
                    compare.assets(folder)
            package(folder, "v17.0.0", coverage=raw)
            with self.assertRaisesRegex(Mismatch, "another release"):
                compare.assets(folder)

    def test_coverage_method_changes_hide_deltas(self):
        data = compare.candidate()["coverage"]
        for key, value in (
            ("version", "0.0"),
            ("testsSha256", "a" * 64),
            ("testsPassed", data["testsPassed"] + 1),
            ("sourceFiles", {}),
        ):
            other = {**data, key: value}
            with self.subTest(key=key):
                result = compare.coverage_change(data, other)
                self.assertFalse(result["matched"])
                self.assertIsNone(result["lines"]["percentage_points"])
                self.assertIsNone(result["branches"]["percentage_points"])
                self.assertEqual(result["lines"]["after"], data["totals"]["lines"])
        missing = compare.coverage_change(None, data)
        self.assertIsNone(missing["lines"]["before"])
        self.assertIsNotNone(missing["lines"]["after"])
        self.assertFalse(missing["matched"])

    def test_reject_unpublished_v15_rebuild(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            package(folder, compare.V15)
            with self.assertRaisesRegex(Mismatch, "published"):
                compare.assets(folder)


if __name__ == "__main__":
    unittest.main()
