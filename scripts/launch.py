"""Stage a single portable file and print GitHub launch links. No network access."""

import argparse
import hashlib
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TOUR = ROOT / "demo/interactive/index.html"


def links(repository, page_url=None):
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", repository
    ) or repository.split("/")[1] in (".", ".."):
        raise ValueError("Expected a GitHub owner/repository pair")
    workflow = f"https://github.com/{repository}/actions/workflows/evidence.yml"
    badge = f"[![Release evidence]({workflow}/badge.svg?branch=main)]({workflow})"
    if page_url is None:
        return badge
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._/-]*)?", page_url):
        raise ValueError("Use the HTTPS site URL returned by the successful deployment")
    parts = urlsplit(page_url)
    if any(
        not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
        for label in parts.netloc.split(".")
    ) or {"..", "."}.intersection(parts.path.split("/")):
        raise ValueError("Invalid site URL")
    if parts.netloc.lower().endswith(".github.io"):
        owner, name = repository.lower().split("/")
        root = owner + ".github.io"
        expected = "" if name == root else "/" + name
        if parts.netloc.lower() != root or parts.path.lower().rstrip("/") != expected:
            raise ValueError("The GitHub Pages URL belongs to a different repository")
    return badge + " · [Open the interactive tour](" + page_url + ")"


def stage(target):
    """Copy only index.html into a fresh directory after the bundle check."""
    if not TOUR.is_file() or TOUR.is_symlink() or TOUR.resolve() != TOUR:
        raise ValueError("Expected a regular portable tour file")
    body = TOUR.read_bytes()
    if not body.startswith(b"<!DOCTYPE html>") or not body.endswith(b"</html>\n"):
        raise ValueError("Expected a complete portable tour")
    target.mkdir(mode=0o700)
    (target / "index.html").write_bytes(body)
    return hashlib.sha256(body).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    markdown = commands.add_parser(
        "links", help="Print README Markdown for a known repository"
    )
    markdown.add_argument("repository")
    markdown.add_argument(
        "--page-url", help="Actual HTTPS output from a successful Pages deployment"
    )
    package = commands.add_parser(
        "stage",
        help="Copy only the verified tour into a new directory and print its SHA-256",
    )
    package.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode == "links":
            print(links(args.repository, args.page_url))
        else:
            print(stage(args.directory))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
