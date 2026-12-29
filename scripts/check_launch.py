"""Focused safeguards for publication, attribution and replay. Run offline."""

import copy
import json
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import brief156, kit_review, launch_bundle, portfolio, release_assets
from scripts.replay_webkit import RECORD, check


class Checks(unittest.TestCase):
    def test_reject_unknown_revisions_changed_control_or_deleted_engine(self):
        original = json.loads(RECORD.read_bytes())
        for change in ("revision", "enabledBeforeScripts", "engine", "afterScripts"):
            records = copy.deepcopy(original)
            if change == "revision":
                records[0]["revision"] = records[1]["revision"]
            elif change == "engine":
                records[1]["samples"].pop()
            else:
                records[0]["samples"][0][change] = False
            with self.assertRaises(ValueError):
                check(records)

    def test_project_and_run_must_both_match(self):
        label, path, repo, number, run = portfolio.PROJECTS[0]
        for n, i in ((number + 1, run), (number, run + 1)):
            with self.assertRaises(ValueError):
                portfolio.project(label, path, repo, n, i)

    def test_self_review_is_pinned_independently_of_run_status(self):
        name = "self-review15.json"
        self.assertIn(name, portfolio.FINGERPRINTS)
        with (
            patch.dict(portfolio.FINGERPRINTS, {name: "0" * 64}),
            self.assertRaisesRegex(ValueError, "Changed historical evidence"),
        ):
            portfolio.validate()

    def test_cli_and_display_reach_same_conclusion(self):
        records = portfolio.validate()
        self.assertEqual(
            records, json.loads((portfolio.LAUNCH / "portfolio.json").read_bytes())
        )
        self.assertEqual([r["decision"] for r in records["reviews"]].count("BLOCK"), 2)
        self.assertTrue(
            all(r["verdict"] == "Insufficient evidence" for r in records["public"])
        )

    def test_proposal_overlap_matches_every_public_entry_point(self):
        claim = portfolio.validate()["summary"]
        root = portfolio.ROOT.parent
        for filename in ("README.md", "docs/LAUNCH15.md", "docs/RELEASE15.md"):
            with self.subTest(document=filename):
                portfolio.check_claim((root / filename).read_text(), claim)
        for change in (
            claim.replace("8", "6"),
            claim.replace("also ", ""),
            claim + claim,
        ):
            with self.assertRaises(ValueError):
                portfolio.check_claim(change, claim)

    def test_reject_incomplete_or_misclassified_proposals(self):
        proposals = json.loads((portfolio.ROOT / "self-review15.json").read_bytes())[
            "proposals"
        ]
        reviews = portfolio.replay()
        for kind in ("head", "path", "decision", "missing", "scope", "duplicate"):
            prs = copy.deepcopy(proposals)
            rows = copy.deepcopy(reviews)
            if kind == "head":
                prs[0]["tested"] = prs[0]["base"]
            elif kind == "path":
                prs[0]["changed"] = []
            elif kind == "decision":
                rows[1]["decision"] = "REVIEW"
            elif kind == "missing":
                rows[3]["missing"] = []
            elif kind == "scope":
                rows[1]["unmapped"] = 1
            else:
                prs.append(prs[0])
            with self.subTest(case=kind), self.assertRaises(ValueError):
                portfolio.proposal_claim(prs, rows)

    def test_featured_media_matches_the_download_guide_and_release(self):
        root = portfolio.ROOT.parent
        name = kit_review.MEDIA
        film = root / kit_review.FILM
        guide = release_assets.notes().decode()
        notes = (root / kit_review.SCRIPT).read_text()
        self.assertEqual(brief156.OUT, root / kit_review.CASE_STUDY)
        self.assertEqual(brief156.OUT.stem, name)
        self.assertEqual(film.stem, name)
        self.assertIn(film.name, notes)
        self.assertIn(brief156.OUT.name, notes)
        for attachment in (
            "Case-study.pdf",
            "Release-review.pdf",
            "Portfolio.pdf",
            "Performance.json",
            "Coverage.json",
            "Release-comparison.md",
            "Demonstration.mp4",
            "Transcript.txt",
        ):
            self.assertIn(release_assets.COPIES[attachment], guide)
        self.assertIn(portfolio.validate()["summary"], notes)
        self.assertIn(b"02:00", launch_bundle.transcript(notes))

        # Inspect the v0 movie header in this fast-start export. The film
        # generator also decodes the entire video before replacing it.
        with film.open("rb") as stream:
            header = stream.read(65536)
        self.assertEqual(header[4:8], b"ftyp")
        movie = header.index(b"mvhd")
        self.assertLess(header.index(b"moov"), movie)
        self.assertEqual(header[movie + 4], 0)
        scale, duration = struct.unpack_from(">II", header, movie + 16)
        self.assertGreater(scale, 0)
        self.assertEqual(duration, 120 * scale)
        samples = header.index(b"stsz", movie)
        self.assertEqual(struct.unpack_from(">I", header, samples + 12)[0], 2880)

    def test_release_export_refuses_substitution_or_extra_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "draft"
            assets = {"notes.md": b"review", "Start.html": b"demo"}
            release_assets.prepare(folder, assets)
            release_assets.prepare(folder, assets)
            with self.assertRaises(ValueError):
                release_assets.prepare(
                    folder, {"notes.md": b"other", "Start.html": b"demo"}
                )
            self.assertEqual((folder / "notes.md").read_bytes(), b"review")
            extra = folder / "other"
            extra.write_bytes(b"unexpected")
            with self.assertRaises(ValueError):
                release_assets.verify_set(folder, assets)
            extra.unlink()
            html = folder / "Start.html"
            html.unlink()
            with self.assertRaises(ValueError):
                release_assets.verify_set(folder, assets)
            html.symlink_to(folder / "notes.md")
            with self.assertRaises(ValueError):
                release_assets.verify_set(folder, assets)

    def test_published_pdf_destinations_and_replaced_link(self):
        check = ["node", "scripts/kit_pdfs.cjs"]
        root = portfolio.ROOT.parent
        subprocess.run(check, cwd=root, check=True, timeout=20)
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)
            (copy / "Case-study.pdf").write_bytes(
                (root / kit_review.CASE_STUDY).read_bytes()
            )
            briefs = {
                "Release-review.pdf": (root / kit_review.PUBLICATION).read_bytes(),
                "Portfolio.pdf": (root / kit_review.PORTFOLIO).read_bytes(),
            }
            for name, body in briefs.items():
                (copy / name).write_bytes(body)
            for name, body in briefs.items():
                with self.subTest(name=name):
                    changed = body.replace(b"/pull/9", b"/pull/0")
                    self.assertNotEqual(body, changed)
                    (copy / name).write_bytes(changed)
                    run = subprocess.run(
                        [*check, tmp],
                        cwd=root,
                        check=False,
                        capture_output=True,
                        timeout=20,
                    )
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn(b"Unexpected PDF destination", run.stderr)
                    (copy / name).write_bytes(body)

    def test_candidate_notes_resolve_only_against_exported_files(self):
        bundle = launch_bundle
        names = {
            *release_assets.COPIES.values(),
            bundle.BUNDLE.name,
            bundle.review.ARCHIVE.name,
            "SHA256SUMS",
        }
        items = {name: b"example" for name in names}
        items["Release-notes.md"] = release_assets.notes()
        self.assertEqual(len(items), 18)
        self.assertTrue(
            {
                bundle.RELEASE + "-portfolio.pdf",
                "Performance.json",
                "Coverage.json",
                "Release-comparison.md",
            }
            <= names
        )
        self.assertNotEqual(kit_review.MEDIA, bundle.RELEASE)
        release_assets.validate_links(items)
        for name in names:
            with self.subTest(name=name), self.assertRaises(ValueError):
                release_assets.validate_links(
                    {k: v for k, v in items.items() if k != name}
                )
        raw = items["Release-notes.md"]
        for bad in (
            b"RELEASE_REVIEW.md",
            b"../docs/RELEASE_REVIEW.md",
            b"Cases.json",
            b"../Verification.md",
            b"Verification.md#unknown",
            b"https://example.invalid",
        ):
            with self.subTest(target=bad), self.assertRaises(ValueError):
                release_assets.validate_links(
                    {
                        **items,
                        "Release-notes.md": raw.replace(
                            b"(Verification.md)", b"(" + bad + b")"
                        ),
                    }
                )
        with self.assertRaisesRegex(ValueError, "version"):
            release_assets.validate_links(
                {
                    **items,
                    "Release-notes.md": raw.replace(
                        bundle.RELEASE.removeprefix("Release-Intelligence-").encode(),
                        b"v0.1.0",
                        1,
                    ),
                }
            )

    def test_attachment_paths_stay_in_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("../other", "/outside", "private/file", "..", "wrong\\name"):
                with self.assertRaises(ValueError):
                    release_assets.prepare(Path(tmp) / "draft", {name: b"x"})


if __name__ == "__main__":
    unittest.main()
