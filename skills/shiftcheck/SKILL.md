---
name: shiftcheck
description: Check whether one timeline move explains a late or early dub.
---
# When is a single move defensible?

Shiftcheck applies after at least one anchor falls outside the timing budget. Compute max(error) minus min(error). If the spread is at most the budget, propose a shift of −(min + max)/2 milliseconds. This centers the worst two residuals around zero and minimizes the maximum absolute error for a constant move. A negative shift advances the dub.

Preview the opposite shift. A 12, 13, 14 ms late sequence suggests advancing by 13 ms. Inspect the head for speech that would be cropped. Extend handles or restore a missing leader before moving anything. Preserve sample rate and pitch. Re-measure on the exported render because encoder delay can return.

Decision: PREVIEW_SHIFT

For wider spreads, inspect interior residuals before suggesting a clock correction. Never chase a growing error with a single head trim.
