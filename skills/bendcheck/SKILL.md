---
name: bendcheck
description: Separate clock-like drift from a local edit, including perfectly matching endpoints.
---
# Do the middle landmarks agree with the endpoints?

Bendcheck applies when the error spread exceeds the budget. At reference time t, interpolate the endpoint errors by elapsed reference time, never landmark ordinal. Subtract the interpolated error from the observed error. Keep the largest absolute residual and its landmark.

If any residual exceeds the budget, hold the global retime. Inspect the adjacent spans for a dropped pause, alternate edit or mismatched marker. A +90 ms middle error between two zero errors survives any endpoint-only test. Add landmarks on both sides before changing audio.

Decision: INSPECT_EDIT

Otherwise report the observed clock slope in ppm, one million times the endpoint error change divided by elapsed reference time in the same units. Positive slope means the dub runs longer. Check declared versus actual rates and export settings. Do a pitch-preserving preview only after confirming a common edit. Sparse anchors cannot establish a cause.

Decision: CHECK_CLOCK
