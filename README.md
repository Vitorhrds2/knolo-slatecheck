# SlateCheck · where does this dub slip?

The first and last pops line up. A hatch still shuts **90 ms late** in the middle.
Stretching the whole track would disturb both good endpoints. SlateCheck flags
the two spans around that hatch and retrieves the inspection advice from a
pinned Knolo image. A different take with the same start needs a clock check.

![The third marker is 90 ms late in one take. The other take drifts 50 ms over ten seconds.](examples/labels/timing.png)

[Use Audacity labels](#bring-a-review-region-back-to-audacity) · [Try the four takes](examples/session.json) · [Read the verified report](examples/verified.json) · [Inspect the rules](skills) · [Check the receipts](evidence)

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

## Bring a review region back to Audacity

Use two **point** label exports from the same edit. Name matching sounds
identically, in playback order. Export one track at a time. After installing
the locked dependencies above, try the bundled synthetic tracks.

```sh
python3 labels.py examples/labels/reference.txt examples/labels/dub.txt --budget-ms 5 --out review
diff -u examples/labels/review.txt review/review.txt
diff -u examples/labels/report.json review/report.json
```

Choose a fresh output directory each time. In the **dub** project, use
**File → Import → Labels** to load [review.txt](examples/labels/review.txt).
Select the region to audition 3–11 seconds. The point label at 8.09 seconds
marks the third sound, 90 ms later than predicted. Check the picture and
add neighboring markers before moving audio. The other three decisions
produce one region covering the measured interval.

The region includes the first 12 hex digits of the published query bundle
digest. Find the full digest, retrieved rule and exact offsets in
[report.json](examples/labels/report.json). The prefix is a lookup aid.
The command checks the complete bundles and replays all three fixed MCP
queries before writing anything to the output folder. No marker names,
file paths or timings enter the queries. Keep the report private if your
own marker names contain sensitive details.

[Audacity format](https://manual.audacityteam.org/man/importing_and_exporting_labels.html)
supported here is UTF-8 with three tab-separated fields per line, equal start
and end in nonnegative seconds (decimal point, up to six fractional digits)
and a unique printable name. Use at least three points. Regions, spectral
rows, reordered names and extra precision are rejected. Integer microseconds
preserve the exported timestamps. For sample-level precision, use the JSON
workflow above. Neither workflow changes audio or verifies your choice of
landmarks.

## Check a handoff before importing

Two cuts can produce **identical** offsets and review regions. In the example,
move the first pop from 1 s to 0.5 s in both tracks. The hatch still slips by
90 ms. The Knolo query still verifies. Which cut did the editor review?

Keep the whole output folder. After installing the dependencies above,
try the bundled handoff. Replace the last argument with your own review
folder when you have the matching inputs and tolerance.

```sh
python3 labels.py examples/labels/reference.txt examples/labels/dub.txt --budget-ms 5 --check examples/labels
# Expected: Match: label session, verified report and review track.
python3 -m unittest -v test_handoff.HandoffTests.test_equal_offsets_and_equal_review_can_hide_another_session
```

The check runs locally and leaves the review untouched. A mismatch exits
with status 2. Check the named file before re-exporting into a new folder.

| Check | What it catches |
| --- | --- |
| `session.sha256` | Different names, positions on either clock, order or budget. Equivalent decimal formats and line endings normalize to the same session. |
| Knolo receipt verification and MCP replay | A broken pack, query or guidance lookup. Only the three fixed queries reach MCP. |
| `report.json` and `review.txt` | Any byte difference from the regenerated advice, full query citation or import track. Preserve output bytes in transit. |

Old exports lack the session digest and need a fresh export. The digest is
a local mix-up check. It provides no proof of authorship or audio identity.
A person who can replace the entire handoff can also regenerate it.
Keep all three files private when working with real annotations.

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
notes, examples, implementation, Audacity workflow, chart and tests, ran the
verification, and prepared the submission on the entrant's behalf.
