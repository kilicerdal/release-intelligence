"""Force each policy guard on and off in memory, then find a killing witness."""

import ast
import inspect
from types import CodeType, FunctionType

from . import policy

# Literal expected outcomes are separate from the functions under mutation.
MATRIX = {
    policy.violation: (
        ((True, True), False),
        ((True, False), True),
        ((False, True), True),
        ((False, False), True),
    ),
    policy.wave_action: (
        ((0, 1), "Observe"),
        ((0, 2), "Continue"),
        ((1, 1), "Pause"),
        ((1, 2), "Pause"),
    ),
    policy.decision: (
        ((True, True, False), "BLOCK"),
        ((True, False, True), "BLOCK"),
        ((False, True, False), "REVIEW"),
        ((False, False, True), "CLEAR IN SIMULATION"),
        ((False, False, False), "MAPPED CHECKS PASSED"),
    ),
    policy.enforcement_code: (
        (("BLOCK",), 1),
        (("MAPPED CHECKS PASSED",), 3),
        (("REVIEW",), 3),
        (("CLEAR IN SIMULATION",), 0),
        (("UNKNOWN",), 3),
    ),
}


def _isolated_function(tree, name, namespace):
    """Extract a single trusted function without executing module-level code."""
    code = compile(tree, "<rollout verification>", "exec", optimize=0)
    [body] = [
        item
        for item in code.co_consts
        if isinstance(item, CodeType) and item.co_name == name
    ]
    return FunctionType(body, namespace)


def _variants(rule):
    # Only parse the trusted local policy functions listed above.
    syntax = ast.parse(inspect.getsource(rule))
    for node in ast.walk(syntax):
        if isinstance(node, ast.If):
            guards = [node.test]
        elif isinstance(node, ast.BoolOp):
            guards = node.values
        else:
            continue
        for index, original in enumerate(guards):
            for forced in (False, True):
                replacement = ast.copy_location(ast.Constant(value=forced), original)
                if isinstance(node, ast.If):
                    node.test = replacement
                else:
                    guards[index] = replacement
                yield (
                    ast.unparse(original),
                    forced,
                    _isolated_function(syntax, rule.__name__, {"__builtins__": {}}),
                )
            if isinstance(node, ast.If):
                node.test = original
            else:
                guards[index] = original


def audit():
    rows = []
    for rule, cases in MATRIX.items():
        if any(rule(*inputs) != expected for inputs, expected in cases):
            raise ValueError(f"Invalid unmodified control for {rule.__name__}")
        for guard, forced, mutant in _variants(rule):
            row = {
                "rule": rule.__name__,
                "guard": guard,
                "forced": forced,
                "status": "Survived",
            }
            for inputs, expected in cases:
                actual = mutant(*inputs)
                if actual != expected:
                    row.update(
                        status="Killed",
                        inputs=list(inputs),
                        expected=expected,
                        observed=actual,
                    )
                    break
            rows.append(row)
    return rows
