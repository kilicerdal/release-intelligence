"""Release decisions shared by the replay, shadow probes and terminal."""


def violation(reference_ok, release_ok):
    return not reference_ok or not release_ok


def wave_action(differences, cohorts):
    """One discrepant order stops the rollout even below the aggregate alarm."""
    if differences:
        return "Pause"
    if cohorts < 2:
        return "Observe"
    return "Continue"


def decision(blocked, review, simulated):
    """A negative observation outranks a review request or a positive result."""
    if blocked:
        return "BLOCK"
    if review:
        return "REVIEW"
    if simulated:
        return "CLEAR IN SIMULATION"
    return "MAPPED CHECKS PASSED"


def enforcement_code(verdict):
    # Imported JUnit does not authenticate its execution, even with matching Git refs.
    if verdict == "BLOCK":
        return 1
    if verdict == "CLEAR IN SIMULATION":
        return 0
    return 3
