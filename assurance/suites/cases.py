"""Only fixed, reviewed workshop cases can cross the native execution boundary."""

from dataclasses import dataclass
from hashlib import sha256

from assurance.blind.drafts import contract, qualify
from assurance.lab.drafts import drafts
from assurance.lab.scenarios import corrected, execute, scenario
from assurance.study import provider

LANGUAGES = ("pytest", "Playwright", "REST Assured")
FAULTS = {
    "timeout": ("attempt_key", "per_attempt", "balance"),
    "high": ("authorization_order", "remaining_balance_first", "statuses"),
    "normal": ("rounding_fee", "one_cent", "balance"),
    "funds": ("overdraft_limit", "allow", "statuses"),
    "exact": ("inclusive_boundary", "exclusive", "statuses"),
    "replay": ("settled_replay", "post_again", "balance"),
    "repeat": ("second_timeout", "charge_again", "balance"),
}
ASSERTIONS = ("statuses", "balance", "debits", "state", "identity")
BUILDS = ("faulty", "repaired")
SMOKE = "status_only"
COPY = "full_copy"


def target(key):
    name, value, _ = FAULTS[key]
    return provider({name: value})


def outcomes():
    """Check each signature on clean accounts against independent arithmetic."""
    result = {}
    for key, (fault, _, field) in FAULTS.items():
        case = scenario(key)
        expected = contract(case.amount, case.timeouts)
        observed = execute(target(key), case)["actual"]
        repair = execute(corrected, case)["actual"]
        differing = [f for f in ASSERTIONS if observed[f] != expected[f]]
        if not differing or differing[0] != field or expected != repair:
            raise ValueError(f"Unexpected fault signature for {key}")
        result[key] = {
            "fault": fault,
            "assertion": field,
            "amountCents": case.amount,
            "expected": expected,
            "actual": observed,
        }
    return result


@dataclass(frozen=True)
class Probe:
    key: str
    build: str
    variant: str = "full"

    def __post_init__(self):
        if (
            self.key not in FAULTS
            or self.build not in BUILDS
            or self.variant not in {"full", SMOKE, COPY}
            or self.key != "timeout"
            and self.variant != "full"
        ):
            raise ValueError("Unsupported workshop case")

    @property
    def name(self):
        return f"{self.key}_{self.variant}_{self.build}"

    @property
    def fields(self):
        return ("statuses",) if self.variant == SMOKE else ASSERTIONS

    @property
    def assertion(self):
        return (
            FAULTS[self.key][2]
            if self.build == "faulty" and self.variant != SMOKE
            else None
        )


def probes():
    names = [(key, "full") for key in FAULTS] + [("timeout", COPY), ("timeout", SMOKE)]
    return [Probe(key, build, variant) for key, variant in names for build in BUILDS]


def original(key):
    case = scenario(key)
    # Recompute the literal and structural checks at the executable boundary.
    return qualify(case, drafts(case))


def template_digests():
    return {
        key: {
            lang: sha256(source.encode()).hexdigest()
            for lang, source in original(key).items()
        }
        for key in FAULTS
    }


def adapt(probe, language, port):
    """Rebind fixed fixtures, endpoints and names. No uploaded code or AI text."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Expected a private test server port")
    source = original(probe.key)[language]
    case = scenario(probe.key)
    smoke = probe.variant == SMOKE
    if language == "pytest":
        if probe.build == "faulty":
            source = source.replace(
                "def test_regression():",
                f"from assurance.suites.cases import target\ncorrected = target('{probe.key}')\n\ndef test_regression():",
            )
        if smoke:
            source = (
                source.partition("    assert actual == ")[0]
                + f'    assert actual["statuses"] == {case.expected()["statuses"]}\n'
            )
        return source
    root = f"http://127.0.0.1:{port}/{probe.name}/accounts"
    source = source.replace("http://127.0.0.1:8114/repaired/accounts", root)
    if language == "Playwright":
        source = source.replace('"settlement regression"', f'"{probe.name}"')
        if smoke:
            source = source.partition("  const result =")[0] + "});\n"
            source = (
                "\n".join(
                    line
                    for line in source.splitlines()
                    if "if (response.ok())" not in line
                )
                + "\n"
            )
    else:
        source = source.replace("DraftTest", probe.name + "Test")
        if smoke:
            source = (
                source.partition("      if (r.statusCode()")[0]
                + "    }\n"
                + next(
                    line
                    for line in source.splitlines()
                    if "assertEquals(List.of" in line
                )
                + "\n  }\n}\n"
            )
    return source
