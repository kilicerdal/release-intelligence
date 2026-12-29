"""Check shipped Markdown and the executable installation recipes without running Markdown."""

import html
import posixpath
import re
from urllib.parse import unquote

# Changes to the setup commands must also update the trusted rehearsal.
# Never execute a string read from a Markdown file.
NATIVE = (
    "chmod u+x ./ri",
    "python3.13 -m venv .venv",
    ".venv/bin/pip install -r requirements.txt",
    "npm ci",
    "./ri doctor",
    "npx playwright install chromium --only-shell",
    "sh scripts/start.sh --seed",
)
RECIPES = {
    "Docker quick start": ("sh scripts/docker-demo.sh",),
    "Native setup": NATIVE,
    "Rerun the Java investigation": (
        ".venv/bin/python -m scripts.regression129 --verify --out .local/LOAN-14-investigation.zip",
    ),
}
INPUTS = (
    "ri",
    "scripts/docker-demo.sh",
    "scripts/start.sh",
    "scripts/regression129.py",
    "requirements.txt",
    "package.json",
    "package-lock.json",
    "compose.yaml",
    "Dockerfile",
)


def setup(markdown, entries):
    """Bind each advertised shell recipe to the reviewed entry point."""
    for name in INPUTS:
        if not entries.get(name):
            raise ValueError(f"Missing setup input: {name}")
    if not entries["ri"].startswith(b"#!/bin/sh\n"):
        raise ValueError("Expected a POSIX launcher")
    sections = re.split(r"^### (.+)$", markdown, flags=re.MULTILINE)
    for title, commands in RECIPES.items():
        matches = [
            body for key, body in zip(sections[1::2], sections[2::2]) if key == title
        ]
        if len(matches) != 1:
            raise ValueError(f"Missing or duplicated setup section: {title}")
        blocks = re.findall(
            r"^```sh\n(.*?)\n```$", matches[0], re.MULTILINE | re.DOTALL
        )
        if blocks != ["\n".join(commands)]:
            raise ValueError(f"Setup commands differ from the tested sequence: {title}")


def prose(markdown):
    """Leave fenced example headings and links out of the document outline."""
    fence = ""
    for line in markdown.splitlines():
        if fence:
            if re.fullmatch(
                r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line
            ):
                fence = ""
            continue
        opener = re.match(r" {0,3}(`{3,}|~{3,})", line)
        if opener:
            fence = opener[1]
        else:
            yield line


def anchors(lines):
    """Recognize the ATX headings used here, repeated titles and explicit HTML anchors."""
    seen = set()
    for line in lines:
        seen.update(
            re.findall(r'<(?:a|h[1-6])\s+(?:name|id)=["\x27]([^"\x27]+)["\x27]', line)
        )
        match = re.match(r"^ {0,3}#{1,6}\s+(.+)$", line)
        if not match:
            continue
        title = re.sub(r"\s+#+\s*$", "", match[1]).strip()
        title = re.sub(r"!?\[([^]]*)\]\([^)]+\)", r"\1", title)
        title = html.unescape(re.sub(r"<[^>]+>", "", title))
        base = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        name = base
        index = 0
        while name in seen:
            index += 1
            name = f"{base}-{index}"
        seen.add(name)
    return seen


def validate_links(entries):
    docs = {
        name: list(prose(content.decode()))
        for name, content in entries.items()
        if name.endswith(".md")
    }
    headings = {name: anchors(lines) for name, lines in docs.items()}
    links = fragments = 0
    for name, lines in docs.items():
        for target in re.findall(r"\]\(([^)\n]+)\)", "\n".join(lines)):
            raw = target.strip().strip("<>")
            if raw.startswith(("http://", "https://", "mailto:")):
                continue
            path, _, fragment = raw.partition("#")
            path = unquote(path.split("?")[0])
            dest = (
                posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
                if path
                else name
            )
            if dest not in entries:
                raise ValueError(f"Missing from package: {name} → {target}")
            links += 1
            if fragment and dest in headings:
                if unquote(fragment) not in headings[dest]:
                    raise ValueError(f"Missing Markdown section: {name} → {target}")
                fragments += 1
    return links, fragments


def edition(release):
    """One source of truth for the active guide and versioned report paths."""
    match = re.fullmatch(r"Release-Intelligence-(v\d+\.\d+)\.\d+(?:-rc\.\d+)?", release)
    if not match:
        raise ValueError(f"Invalid release identifier: {release}")
    return match[1]


def release_instructions(entries, release):
    """Reject working links to obsolete instructions, even in shell examples.

    Limit this to the active instructions. Earlier reports and media keep their
    own versions, and historical documentation remains independently readable.
    """
    version = edition(release)
    guide = version.upper().replace(".", "") + ".md"
    card = f"evaluation/{version}/verification.json"
    cases = f"evaluation/{version}/executions.json"
    archive = release + ".zip"
    recount = f"python3 -I -S scripts/check_executions.py {cases} {card}"
    rebuild = guide + "#rebuild-the-candidate"
    publish = guide + "#before-publication"
    clone = guide + "#rehearse-a-new-clone"
    release_sections = {link.partition("#")[2] for link in (rebuild, publish, clone)}
    guide_path = "docs/" + guide
    if guide_path not in entries:
        raise ValueError(f"Missing release instructions: {guide_path}")
    guide_sections = anchors(prose(entries[guide_path].decode()))
    # A link inside a fenced example cannot replace a real navigation link.
    required = {
        "README.md": ("docs/" + guide, card, cases, "docs/START_HERE.md"),
        "docs/README.md": (guide, "../" + card, "START_HERE.md"),
        "docs/ENGINEERING129.md": (rebuild,),
        "docs/PUBLICATION.md": (publish,),
        "docs/VERIFY.md": (rebuild, publish, clone),
        "docs/VERIFICATION11.md": (publish,),
        "docs/" + guide: (),
    }
    for name, destinations in required.items():
        if name not in entries:
            raise ValueError(f"Missing release instructions: {name}")
        text = entries[name].decode()
        links = re.findall(r"\]\(([^)\n]+)\)", "\n".join(prose(text)))
        for target in destinations:
            if target not in links:
                raise ValueError(f"Missing current release link in {name}: {target}")
        for target in links:
            path, _, anchor = unquote(target.strip("<>")).partition("#")
            # Validate each link even if a second copy has the right fragment.
            destination = (
                posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
                if path
                else name
            )
            if anchor in release_sections and path and destination != guide_path:
                raise ValueError(f"Outdated release instructions in {name}: {target}")
            if destination == guide_path and anchor and anchor not in guide_sections:
                raise ValueError(f"Missing release section in {name}: {target}")
        # Include the code fences here. A second, stale recipe is also an error.
        # The publication log intentionally cites older audits in its narrative.
        recipes = re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
        commands = "\n".join(recipes).splitlines()
        records = "\n".join(commands) if name == "docs/PUBLICATION.md" else text
        for record in re.findall(
            r"evaluation/v[\d.]+/(?:executions|verification)\.json", records
        ):
            if record not in (card, cases):
                raise ValueError(f"Outdated release record in {name}: {record}")
        for path in re.findall(
            r"Release-Intelligence-v\d+\.\d+\.\d+(?:-rc\.\d+)?(?=\.zip\b|[/\x22\x27\s]|$)",
            text,
        ):
            if path != release:
                raise ValueError(f"Outdated release archive in {name}: {path}")
        assignments = [
            line.strip() for line in commands if line.strip().startswith("archive=")
        ]
        if name in {"docs/VERIFY.md", "docs/PUBLICATION.md", "docs/" + guide}:
            expected = 2 if name == "docs/" + guide else 1
            if assignments != [f"archive=.local/releases/{archive}"] * expected:
                raise ValueError(
                    f"Missing or inconsistent release archive command in {name}"
                )
        if (
            name in {"docs/" + guide, "docs/VERIFICATION11.md"}
            and commands.count(recount) != 1
        ):
            raise ValueError(f"Missing current release recount command in {name}")
        if name == "docs/" + guide and not text.startswith(
            "# Release Intelligence · "
            + release.removeprefix("Release-Intelligence-")
            + "\n"
        ):
            raise ValueError(f"Outdated release title in {name}")
