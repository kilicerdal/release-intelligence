# What caused this evidence rejection?

Open **Evidence intake → Evidence integrity** in the local app, or follow `/intake#integrity`. A rejected XML report also offers **Explore evidence checks**. Use **Back to intake** to return to the selected report in memory.

The [dashboard](../app/intake/Integrity.tsx) runs nine generated samples through the [local validators](../assurance/intake/integrity.py). Choose a sample to see its contents, the actual parser response and the safest next step. **Run again** requests new results. The endpoint uses intake permissions, disables caching and takes no uploaded data. Unexpected outcomes are marked separately.

| Evidence | Expected acceptance                 | Expected rejections                                 |
| -------- | ----------------------------------- | --------------------------------------------------- |
| JUnit    | One named case with matching totals | Contradictory counters, failure buried inside a log |
| PNG      | Complete 2 × 2 RGB image            | Signature with no image, changed checksum           |
| Trace    | One paired call and a network entry | Interrupted call, incomplete ZIP directory          |

Three accepted and six rejected samples mean all checks behaved as expected. Those results describe the examples only. They establish neither the origin of a file nor the correctness of a release.

## Why a plausible total can still be wrong

A suite declaring both `failures="0"` and `Failures="1"` is ambiguous. The [shared reader](../assurance/intake/junit.py) compares normalized local names before looking up counters. It rejects mixed case, namespaces, compatibility characters and disguised separators on recognized counter names. Canonical counters must still agree with their individual outcomes. A lowercase suite attribute `disabled="0"` is supported for native reports. A nonzero value would hide unaccounted cases.

The [reader matrix](../tests/test_integrity14.py) extends the [original checks](INTEGRITY14.md) with 13 counter variants. All 40 malformed inputs must produce the same rejection across 18 entry points, including the parser extracted from the standalone Java replay. These combinations are assertions within the suite.

## What happens to attachments

The [collector and importer](../artifacts.py) validate supplied browser attachments before counting the evidence as complete. A missing expected attachment remains visible as missing. Corrupt bytes stop the import. Retrieve the original or collect a new run before retrying.

- **Screenshots** use non-interlaced 8-bit RGB or RGBA. The [validator](../scripts/attachment_integrity.py) checks the header, chunk order and checksums, final marker, exact decompressed row sizes and row filters. Bounds are 8,192 pixels per side, 8,388,608 pixels total and 4,096 chunks. Release archive checks also inspect PNGs.
- **Browser traces** require a complete ZIP with unique safe names, readable members, a test trace and a nonempty network entry. Native recordings must start with a context and close recorded calls. Observed routes are checked separately during import. The optional synthetic demo accepts only the specific normalized trace notice and route file. Both formats have a 32 MiB attachment bound. Traces also limit the expanded archive to 32 MiB and 1,024 entries.

Run these focused checks in the configured environment.

```sh
.venv/bin/python -m pytest -q tests/test_integrity14.py tests/test_integrity144.py
```

[Full verification](VERIFY.md) also exercises [collector corruption](../tests/test_artifacts.py) and the [browser flows](../e2e/integrity144.spec.ts).
