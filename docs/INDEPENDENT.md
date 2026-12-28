# OpenAPI compatibility · 102 breaks detected, 84 false alarms removed

**All 102 breaking changes received a Breaking verdict. All 84 compatible changes cleared.** The corrected checker required no manual reviews and produced no comparison errors on the original 186 cases. Both descriptions of the old request produced identical results.

[Compare the two checks locally](http://127.0.0.1:3000/signals#contract/R3/R4) · [Original report](../evaluation/independent/report.json) · [Corrected report](../evaluation/independent/current/report.json) · [Individual verdicts](../evaluation/independent/current/predictions.json)

![The original and corrected checker both catch the breaks. The old warning on a one-character string is now resolved.](../showcase/contract-v5.png)

## What changed

| Check | Actual breaks flagged | Compatible changes flagged | Compatible changes cleared | Review only |
| --- | ---: | ---: | ---: | ---: |
| Original, one allowed value | 102 / 102 | 84 / 84 | 0 / 84 | 37 |
| Corrected, one allowed value | 102 / 102 | 0 / 84 | 84 / 84 | 0 |
| Original, same value with extra constraints | 102 / 102 | 84 / 84 | 0 / 84 | 81 |
| Corrected, same value with extra constraints | 102 / 102 | 0 / 84 | 84 / 84 | 0 |

Each row uses the same 186 examples. Strict mode counts both Breaking and Review as flags. The original check identified 91 breaks directly and flagged another 11 for review in the first description. The new result requires a direct breaking finding for every actual break. The [regression check](../tests/test_independent.py) also fails if a review is hidden behind a correct breaking finding.

The development team knew the original outcomes. This regression measures the repair on disclosed examples. An independent estimate of performance on unseen contracts still requires new cases.

## How the comparison works

In OpenAPI 3.1, an old client must still be able to send each of its valid requests. For responses the direction reverses. The client must accept every response the new provider can emit. When that sending side uses `enum` or `const`, the [checker](../assurance/signals/finite.py) has a finite list of candidates.

1. Check whether both schemas use supported rules and dialects. The standard JSON Schema Draft 2020-12 and OpenAPI 3.1 base dialects share the validation rules used here. A schema can set its own dialect. [OpenAPI schema dialects](https://spec.openapis.org/oas/v3.1.0.html#specifying-schema-dialects)
2. Remove candidates ruled out by other sender constraints. An example, default or sample response cannot define the allowed set.
3. Test each remaining value against the whole receiving schema using the pinned local validator. Numeric equality includes `1` and `1.0`. Boolean `true` remains distinct, including inside arrays and objects. [JSON Schema instance equality](https://json-schema.org/draft/2020-12/json-schema-core.html#section-4.2.2)
4. On rejection, identify the sending value by position and report the receiving rule without copying the payload. On success, clear only that schema comparison. Other endpoints, fields and message rules retain their own findings.

The finite check limits each enumeration to 1,024 entries and schema nesting to 32 levels. It requests review for empty effective domains, unsupported dialects, composition, nested references and unsupported keywords. It never retrieves remote schemas. Invalid inputs and numbers that would silently lose precision in the CLI produce input errors. OpenAPI 3.0 and non-enumerated senders continue through the structural comparison. These limits matter when evaluating a new API.

## Trace one false alarm

In [maxLength/1/1](https://github.com/json-schema-org/JSON-Schema-Test-Suite/blob/3fd78f0414f164251f040e7aa9c0b386ebc06971/tests/draft2020-12/maxLength.json), the only old request value is `"f"`. It fits the new maximum of two characters. In the paired case with `"foo"`, the same rule rejects the request. The checker clears the first change and reports `maxLength` for the second.

The [archived comparator](../evaluation/independent/baseline.py) checked the new length limit separately from the enumeration. It also routed a changed dialect declaration to review. Every upstream schema group declared its dialect, so the old check flagged even the compatible inputs. Adding redundant constraints changed 44 severities without changing any strict decisions.

| Old request description | Breaking finding on an actual break | Breaking finding on a compatible change | Review only on an actual break | Review only on a compatible change |
| --- | ---: | ---: | ---: | ---: |
| One allowed value | 91 | 58 | 11 | 26 |
| Same value with explicit constraints | 89 | 16 | 13 | 68 |

## What was independent

The [JSON Schema Test Suite](https://github.com/json-schema-org/JSON-Schema-Test-Suite/tree/3fd78f0414f164251f040e7aa9c0b386ebc06971/tests/draft2020-12) supplied the schemas, values and validity labels. The project supplied the [adapter](../assurance/independent.py) and the existing comparator. The [study plan](../evaluation/independent/protocol.json) fixed the comparator fingerprint, inputs to select and scoring rule before scoring. It uses every group and test in nine Draft 2020-12 files covering enumeration, type, required properties and six bounds. Repeated values remain in their original groups.

Each example becomes a pair of [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0.html#schema-object) request bodies. The old body accepts exactly the example value. The new body uses the upstream schema unchanged. If the upstream label says the value is invalid, an existing client loses its only valid request. The second run adds true constraints derived solely from that value. Both old descriptions allow exactly the same request.

The prediction step reads [schemas and values](../evaluation/independent/inputs.json) with descriptions and answers removed. Both sets of [predictions](../evaluation/independent/predictions.json) were recorded before joining the [answer key](../evaluation/independent/labels.json). The original comparator remains archived byte for byte. These examples were newly imported for this exercise. The labels are public and the study was run here without an outside evaluator or a third-party timestamp. Prior exposure cannot be independently ruled out. Future replays use disclosed cases.

This exercise tests a narrow compatibility rule with constructed contract pairs. It gives no estimate of incident frequency, model accuracy or the reliability of a complete release decision. In particular, the shared dialect declaration and repeated schema groups limit what can be inferred from these counts.

## Reproduce offline

Install the pinned [Python dependencies](../requirements.txt) once, then run these commands offline. They require no database, model or API key.

```sh
.venv/bin/python -m scripts.independent verify
.venv/bin/python -m pytest -q tests/test_independent.py tests/test_contract_boundary.py tests/test_signals.py
```

The [verifier](../scripts/independent.py) checks the original protocol and comparator fingerprint, the [current source and validator version](../evaluation/independent/current/manifest.json), then both sets of predictions before it opens the labels. It recomputes all family counts and totals. IDs use the keyword file, one-based group and one-based example. To inspect a newly generated copy without replacing either record, use a new destination.

```sh
dest=$(mktemp -d)
.venv/bin/python -m scripts.independent regenerate --out "$dest/current"
diff -r evaluation/independent/current "$dest/current"
```

For an additional provenance check, use a local copy of the upstream repository at revision `3fd78f0414f164251f040e7aa9c0b386ebc06971`. This command checks the nine [Git blob IDs](../evaluation/independent/blobs.json) and reproduces both the inputs and labels from the upstream JSON files.

```sh
.venv/bin/python -m scripts.independent verify --source /path/to/JSON-Schema-Test-Suite
```

The extracted data retains the [upstream MIT license](../evaluation/independent/UPSTREAM-LICENSE).
