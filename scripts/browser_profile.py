"""Keep the verification browser separate from the macOS login profile."""

import sys


def firefox_environment(parent):
    if sys.platform != "darwin":
        return {}
    # Give Firefox a disposable macOS home. Precreate its standard
    # folders before macOS can assign deletion-protected home ACLs.
    home = parent / "firefox-home"
    home.mkdir(mode=0o700)
    for folder in (
        "Desktop",
        "Documents",
        "Downloads",
        "Movies",
        "Music",
        "Pictures",
        "Public",
        "Library/Application Support",
        "Library/Caches",
    ):
        (home / folder).mkdir(mode=0o700, parents=True)
    return {"RI_FIREFOX_HOME": str(home)}
