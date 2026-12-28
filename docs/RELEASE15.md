# Release Intelligence v15.0.0

**Two tests passed. Would you ship?**

At $1.05, a half-cent rounding error costs a customer one cent. Across whole-cent prices from $0 to $100, the change underpaid customers at **500 of 10,001 prices**. The repair left **0 mismatches**. Choose a test that catches the error, inspect the repair and save a report explaining your decisions.

[Take the challenge](https://kilicerdal.github.io/release-intelligence/#case-review) · [60-second tour](https://kilicerdal.github.io/release-intelligence/#one-minute) · [Engineering portfolio](https://kilicerdal.github.io/release-intelligence/#portfolio) · [WebKit payment replay](https://kilicerdal.github.io/release-intelligence/#payment-focus)

## Try it in a minute

Download `Release-Intelligence-v15.0.0.html` and open it in a browser with JavaScript enabled. Choose **60-second tour** or **Take the five-minute challenge**. The exercise runs locally without a sign-in, database or model account. The GitHub links need a connection.

- **Engineering portfolio** connects the Java test, Python decision and human review. Compare the original tests, the added assertion and the repair.
- **Engineering evidence** applies the current policy to eight archived dependency proposals. All 8 proposals lacked a tested merge. Two also lacked hosted image checks.
- **Payment replay** compares one initial request and three retries. The faulty provider leaves $900.00 with the original input and $0.01 after the focus fix. It rejects the fourth $333.33 attempt. One safe debit leaves $666.67.
- **WebKit investigation** follows two hosted timeouts to a controlled replay of two revisions in three browser engines. It separates the observed failures from the timing hypothesis.
- **[AI evaluation](https://kilicerdal.github.io/release-intelligence/#ai-evaluation)** compares recorded first replies to eight edits. In a separate study of 120 synthetic receipts, Qwen approved 18 of the 20 shared errors. Inspect the calculations and try a concealed bill. The studies use different tasks and cannot establish a general model ranking.

## Choose a download

| Goal | File |
| --- | --- |
| Work through the whole review offline | Extract `Release-Intelligence-v15.0.0-launch.zip` and open `START-HERE.txt`. It includes the source ZIP. |
| Inspect the implementation | Extract `Release-Intelligence-v15.0.0.zip`, then follow `README.md` and `docs/LAUNCH15.md`. |
| Present the WebKit investigation | Open `Release-Intelligence-v15.0.0-case-study.pdf` and compare all four attempts. |
| Watch the demonstration | Use `Release-Intelligence-v15.0.0-demo.mp4` with `Release-Intelligence-v15.0.0-transcript.txt`. The optional introduction is the earlier 30-second rebate exercise. |
| Verify the results | Read `Verification.md` and recount the two runs from the files below. The quick run overlaps the full suite. |

## Check your copy

With all release attachments in a clean directory, run `shasum -a 256 -c SHA256SUMS`. The offline kit contains a separate manifest for its extracted files. A matching digest checks consistency. It cannot establish authorship. Use the named source ZIP for the recount. GitHub's automatically generated source downloads have different bytes.

After inspecting the checker, run this command with Python 3.11 or newer in the directory containing the attachments.

```sh
python3 -I -S check_executions.py Cases.json Archive-results.json --archive Release-Intelligence-v15.0.0.zip
```

The customer scenarios are synthetic. Public pull requests and workflow records are historical snapshots. Passing a mapped check does not authorize deployment.

[Erdal Kilic](https://github.com/kilicerdal) · [Project and MIT license](https://github.com/kilicerdal/release-intelligence) · [Hosted challenge](https://kilicerdal.github.io/release-intelligence/#case-review)
