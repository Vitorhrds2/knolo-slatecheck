# SlateCheck · where does this dub slip?

The first and last pops line up. A hatch still shuts **90 ms late** in the middle.
Stretching the whole track would disturb both good endpoints. SlateCheck flags
the two spans around that hatch and retrieves the inspection advice from a
pinned Knolo image. A different take with the same start needs a clock check.

[Try the four takes](examples/session.json) · [Read the verified report](examples/verified.json) · [Inspect the rules](skills) · [Check the receipts](evidence)

| Synthetic take | Observation | Next step | Query receipt |
| --- | --- | --- | --- |
| control | 48 kHz vs 44.1 kHz, same times | Retain and audition | [decoded sample](evidence/anchorcheck.json) |
| late | +20 ms at every marker | Preview a −20 ms shift | [constant move](evidence/shiftcheck.json) |
| stretch | +50 ms over 10 seconds, small rounding error | Check a +5,000 ppm slope | [interpolate endpoints](evidence/bendcheck.json) |
| hidden-splice | 0, 0, +90, 0 ms | Inspect cup-down through tail-pop | [interpolate endpoints](evidence/bendcheck.json) |

## Run locally

Use Python 3.9+ and Node 22 with npm on macOS or Linux. The first command
needs only Python. Install the locked dependencies once for offline verification.

```sh
python3 slatecheck.py examples/session.json
npm ci --ignore-scripts --no-audit --no-fund
npm test
python3 proof.py explain examples/session.json > /tmp/slatecheck-result.json
diff -u examples/verified.json /tmp/slatecheck-result.json
```

For your own session, replace the synthetic sample indices with matching
landmarks in decode order. Use three or more named markers including an
interior one, one reference rate and one common dub rate per session.
Use a nonnegative integer tolerance in milliseconds. Positive errors mean late.
Times are exact rational strings, so `5/441` ms stays visible. Hand-pair the
same event in each render. This checks the sampled landmarks only. It cannot
infer lip sync, measure markers from audio or identify the cause of a mismatch.

## Verify this edition

```text
sha256     1dc8cc0c9e95ba3bfbd695082d551602bebe22106f4e97fdbd76281b24dd3151
stateRoot  sha256-53f0b59c8bd3cac73a01a2f683fcb74c2b0aa767580f2ce27100d2febc3485b8
```

```sh
node_modules/.bin/knolo receipt verify evidence/bendcheck.json --pack evidence/skills.v5
node_modules/.bin/knolo receipt cite evidence/bendcheck.json --pack evidence/skills.v5
```

See [verify output](evidence/bendcheck.verify.txt), [cite output](evidence/bendcheck.cite.txt)
and the [export check](evidence/export-report.json), whose output path is relative.
Each of the three bundles has both outputs. A receipt checks query integrity.
It cannot establish the accuracy of a marker, diagnosis or recommendation.

- `npm test` compares all three verify/cite outputs, bundle hashes and pins.
  It also requires rejection of a changed plan and a single flipped image byte.
- `npm run replay` mounts the shipped V5 image over local MCP stdio as
  `box:reader`. It runs three fixed searches, reads each matching object
  with `knolo_get`, checks its text against the source and compares object IDs
  with the published receipts. It exports, verifies and cites fresh redacted
  bundles in a temporary directory. Fresh receipt IDs and timestamps can vary.
- `explain` also runs that replay. It pairs local calculations with guidance
  read from the returned chunks and links each result to the **published**
  query bundle by hash. Marker names and sample data stay outside MCP.
- `python3 proof.py rebuild` builds a separate edition from the three notes
  with knolo-box, checks the export, then mounts and verifies it independently.
  No personal skills, transcripts, credentials or audio are required.

The proof follows Knolo's [pack sharing](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/pack-share-mount.md)
and [receipt workflow](https://github.com/HiveForensics-AI/knolo-core/blob/main/docs/guides/receipt-bundle.md).
The 5 ms budget and all takes are illustrative. Calibrate with your own markers.

## Authorship and license

Original Lane 3 entry for [Knolo #294](https://github.com/HiveForensics-AI/knolo-core/issues/294)
by @Vitorhrds2, licensed under [Apache-2.0](LICENSE). OpenAI Codex created the
notes, examples, implementation and tests, ran the verification, and prepared
the submission on the entrant's behalf.
