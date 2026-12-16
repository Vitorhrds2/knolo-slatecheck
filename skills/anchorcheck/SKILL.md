---
name: anchorcheck
description: Pair audible landmarks across two exports and establish the sign of sync error.
---
# Can I trust a slate comparison?

Anchorcheck starts with a reference render and a candidate dub of the same edit. Mark at least three distinct shared transients, early, interior and late. Pick a door slam or a guide pop preserved in both tracks. A translated syllable may move deliberately. Never pair landmarks by nearest time alone. Check their identities against the picture.

Use strictly increasing sample indices on each decoded track, starting at zero. Keep each track's own sample rate. In milliseconds, error = 1000 × (dub index / dub Hz − reference index / reference Hz). Positive means late. Equal sample indices at different rates can represent different times. Convert exactly before comparing.

If every absolute error is at most the declared tolerance, retain the edit and audition the gaps. Otherwise compare the offset spread, then test the line through the endpoints. The demo's 5 ms window is a synthetic guide-track budget. Set a budget appropriate to the precision of your own markers.

Decision: KEEP
