# A second engineer’s challenge

This exercise needs only Python 3.11 or later. It tests whether evidence improves a reviewer’s first test on an unfamiliar service. No real bike rentals are involved. The supplied settings are a safe control. This is a protocol awaiting independent reviewers.

1. A facilitator makes a private copy of settings.json. An engineer outside the implementation team changes one or more values without disclosing them to the participants. Include unchanged controls. Record the reason separately. Use a fresh directory for each trial.
2. Run the first command below from the repository root. Randomly assign **different** reviewers to the two folders. Give each only their own packet, the commit command and the script. Keep the facilitator files separate. The assisted packet contains one transparent rule suggestion. The solo packet receives no hint. For another change switch arms. Do not reuse an inspected change with the same person.
3. Allow one first test and the same time limit in each arm. Ask for a decision, evidence, and a reason. Record elapsed seconds including any time spent with the hint. Replace the illustrative arguments below with each person's actual choice. Return sealed.json to the corresponding folder. Independently retain the digests before revealing labels. They detect accidental edits, and cannot stop a participant with write access from replacing both files.
4. Reveal only after receiving both decisions. Compare the two first-test outcomes and elapsed times. The scorer independently prices every minute of a day. It keeps abstentions, misses, and decision disagreements. Review candidate logic and the first failing minute together. Save incomplete trials separately. No time-saving claim follows from a single pair.

## Local rehearsal

This example creates a fresh folder and submits two fictional decisions on the supplied control. For an independent trial, substitute the private settings and give each participant only their own packet and submission instruction.

```sh
(
  set -eu
  mkdir -p .local
  trial="$(mktemp -d .local/rehearsal.XXXXXX)/trial"
  python3 examples/challenge/challenge.py prepare "$trial" --settings examples/challenge/settings.json
  python3 examples/challenge/challenge.py commit "$trial/solo" --test hour --decision Hold --seconds 80 --reason "Inspect the first hour boundary"
  python3 examples/challenge/challenge.py commit "$trial/assisted" --test late --decision Proceed --seconds 90 --reason "Check the published daily cap"
  python3 examples/challenge/challenge.py reveal "$trial"
)
```

The control should show zero failing minutes. Reveal requires both decisions. Never count rehearsals as independent observations. Keep the settings, packets, response files and script revision together. Keep reviewer identities and free text private.
