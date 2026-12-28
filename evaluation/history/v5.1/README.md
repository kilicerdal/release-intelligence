# Inputs preserved before the v7 upgrade

These are exact copies of inputs from the local 5.1.0-rc.1 review package, SHA-256 `aa2154511a323152e0b7d72d6aae9aa5038302403c9f9d0f64c2574e927ed71e`. Text copies are data and are never imported as code.

- The original arena draw checks the old collector and registration script. Its recorded prompts, model answers and scoring inputs stay fixed. New draws fingerprint current sources.
- The original queue benchmark verifies the earlier schema, JUnit collector, replay and benchmark module. Fresh measurements use the current implementation. The mutation outcomes must still reproduce.
- The v2 source check retains the exact replay file. The original v5.0 and v5.1 media records identify the archived standalone HTML here. Use the [current portable tour](../../../demo/interactive/index.html) for the tagged PDF.
- Three packaging and verification scripts changed. The distribution audit verifies those earlier bytes against the [v5.1 report](../../v5.1/verification.json).
- The [original CI upload check](scripts/ci_evidence.py.txt) and [workflow](evidence.yml.txt) preserve the v5.1 fingerprints after the v11 evidence changes.

The preserved files explain earlier measurements. They are not a supported alternative release policy.
