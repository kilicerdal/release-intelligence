"""Check references and the actual extracted review kit before delivery."""

import hashlib
import os
import re
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from . import check_executions, documentation, scorecard
from .archive_privacy import scan_archive
from .browser_profile import firefox_environment
from .package_release import RELEASE, ROOT

INVESTIGATION = "LOAN-14-investigation.zip"
SOURCE = RELEASE + ".zip"
INTRO = "showcase/Release-Intelligence-v13-intro.md"
# Historical media keep their original byline, version and timestamps.
MEDIA = "Release-Intelligence-v15.0.0"
FILM = f"showcase/{MEDIA}.mp4"
SCRIPT = f"showcase/{MEDIA}.md"
CASE_STUDY = f"showcase/{MEDIA}.pdf"
PUBLICATION = "app/publication/Release-review.pdf"
PORTFOLIO = "app/portfolio/Portfolio.pdf"
# These downloads must match the nested source even if someone has rebuilt
# the outer manifest after replacing a file.
MIRRORS = {
    "Case-study.pdf": CASE_STUDY,
    "Release-review.pdf": PUBLICATION,
    "Portfolio.pdf": PORTFOLIO,
    "Performance.json": scorecard.RELATIVE.with_name("performance.json").as_posix(),
    "Coverage.json": scorecard.RELATIVE.with_name("coverage.json").as_posix(),
    "Release-comparison.md": scorecard.RELATIVE.with_name("comparison.md").as_posix(),
    "Start.html": "demo/interactive/index.html",
    "Demonstration.mp4": FILM,
}
FILES = {
    "START-HERE.txt",
    "Introduction.txt",
    "Introduction.mp4",
    *MIRRORS,
    "Transcript.txt",
    "Cover.png",
    "LICENSE",
    "Verification.md",
    "Verification.json",
    "Cases.json",
    "Archive-results.json",
    "check_executions.py",
    "Sample-review.json",
    INVESTIGATION,
    SOURCE,
    SOURCE + ".sha256",
    "SHA256SUMS",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def introduction(markdown):
    sections = markdown.split("\n## ")[1:]
    times = [f"00:{n:02}" for n in range(0, 30, 5)]
    require(
        [s[:5] for s in sections] == times
        and all(
            re.fullmatch(r"00:\d\d · [^\n]+\n\n[^\n].*", s.strip(), re.DOTALL)
            for s in sections
        ),
        "Expected six complete five-second introduction scenes",
    )
    return (
        "Release Intelligence · Would you ship it?\n"
        "Introduction.mp4 · 00:30 · Silent · Synthetic cases\n"
        f"Java evidence · {INVESTIGATION}\n\n"
        + "\n\n".join(s.strip() for s in sections)
        + "\n"
    ).encode()


REFERENCE = re.compile(
    r"(?<![\w./-])(?:\.\./)?[\w./-]+\.(?:zip\.sha256|mp4|txt|html|png|pdf|zip|json|md|py)\b",
    re.IGNORECASE,
)


def references(text, document, names):
    """Check literal packaged filenames, including the command run from the source root."""
    require(
        "](" not in text and "://" not in text,
        "Unexpected external or Markdown reference",
    )
    found = set(REFERENCE.findall(text))
    if document == "START-HERE.txt":
        # Resolve these from the extracted inner source, as in the instructions.
        nested = {"README.md", "docs/START_HERE.md", "../Sample-review.json"}
        require(
            nested <= found and "Sample-review.json" in names,
            "Missing nested source instructions",
        )
        found -= nested
    require(found <= names, "Unresolved packaged reference")
    if document == "Introduction.txt":
        require(
            {"Introduction.mp4", INVESTIGATION} <= found,
            "Missing introduction references",
        )
    return found


def verify_folder(root):
    names = {entry.name for entry in root.iterdir()}
    require(names == FILES, "Unexpected review kit inventory")
    for name in names:
        path = root / name
        require(
            path.is_file() and not path.is_symlink() and path.stat().st_size,
            "Missing or empty review asset",
        )
    manifest = "".join(
        hashlib.sha256((root / n).read_bytes()).hexdigest() + "  " + n + "\n"
        for n in sorted(names - {"SHA256SUMS"})
    )
    require(
        (root / "SHA256SUMS").read_bytes() == manifest.encode(),
        "Review kit manifest mismatch",
    )
    for name in (
        "Introduction.txt",
        "START-HERE.txt",
        "Transcript.txt",
        "Verification.md",
    ):
        references((root / name).read_text(encoding="utf-8"), name, names)
    documentation.validate_links(
        {
            name: (root / name).read_bytes() if name.endswith(".md") else b""
            for name in names
        }
    )
    with ZipFile(root / SOURCE) as z:
        prefix = RELEASE + "/"
        extracted = {
            entry.filename[len(prefix) :]: z.read(entry)
            if entry.filename.endswith(".md")
            else b""
            for entry in z.infolist()
            if entry.filename.startswith(prefix)
        }
        documentation.validate_links(extracted)
        for name, original in MIRRORS.items():
            require(
                (root / name).read_bytes() == z.read(RELEASE + "/" + original),
                f"Review asset mismatch: {name}",
            )
        for name in (
            "README.md",
            "docs/START_HERE.md",
            "scripts/check_review.py",
            "ri",
            INTRO,
        ):
            require(
                z.getinfo(RELEASE + "/" + name).file_size > 0,
                "Missing nested reference",
            )
        require(
            (root / "Introduction.txt").read_bytes()
            == introduction(z.read(RELEASE + "/" + INTRO).decode()),
            "Introduction content drifted from the source",
        )
    with ZipFile(root / INVESTIGATION) as z:
        require(
            {"regression.json", "rebate.json", "replay.py", "SHA256SUMS"}
            <= set(z.namelist()),
            "Incomplete Java investigation",
        )
    check_executions.verify(
        (root / "Cases.json").read_bytes(),
        (root / "Archive-results.json").read_bytes(),
        archive=root / SOURCE,
    )


def verify(body, *, browsers=False):
    """Only open the HTML from a byte-matched kit assembled from the reviewed source."""
    totals = scan_archive(body)
    with (
        tempfile.TemporaryDirectory(prefix="ri-kit-") as temp,
        ZipFile(BytesIO(body)) as z,
    ):
        require(
            set(z.namelist()) == {RELEASE + "/" + name for name in FILES},
            "Unexpected kit paths",
        )
        z.extractall(temp)
        root = Path(temp) / RELEASE
        verify_folder(root)
        subprocess.run(
            ["node", "scripts/kit_pdfs.cjs", str(root)],
            check=True,
            cwd=ROOT,
            timeout=30,
        )
        if browsers:
            subprocess.run(
                ["node", "scripts/kit_links.cjs", str(root / "Start.html")],
                check=True,
                cwd=ROOT,
                timeout=90,
            )
            subprocess.run(
                ["node", "scripts/kit_navigation.cjs", str(root / "Start.html")],
                check=True,
                cwd=ROOT,
                env={**os.environ, **firefox_environment(Path(temp).resolve())},
                timeout=150,
            )
    return totals
