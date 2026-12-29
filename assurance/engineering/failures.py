"""Fixed engineering failure labels; never expose exception text or measurements."""

import subprocess

CATEGORIES = frozenset(
    {
        "injected slowdown not detected",
        "private cluster safety check",
        "engineering validation failure",
        "engineering timeout",
        "engineering process failure",
        "engineering infrastructure failure",
        "engineering execution failure",
        "strict timing alert",
    }
)


def category(error):
    if isinstance(error, ValueError):
        if str(error) == "Injected slowdown was missed":
            return "injected slowdown not detected"
        if str(error) in {
            "Refusing a non-drill socket",
            "Private socket cluster required",
        }:
            return "private cluster safety check"
        return "engineering validation failure"
    if isinstance(error, (TimeoutError, subprocess.TimeoutExpired)):
        return "engineering timeout"
    if isinstance(error, subprocess.CalledProcessError):
        return "engineering process failure"
    if isinstance(error, OSError):
        return "engineering infrastructure failure"
    return "engineering execution failure"


class EngineeringFailure(ValueError):
    """Keep available fresh observations while preserving a failing run result."""

    def __init__(self, report, error):
        self.report = {
            **report,
            "validation": {"status": "failed", "category": category(error)},
        }
        super().__init__(self.report["validation"]["category"])
