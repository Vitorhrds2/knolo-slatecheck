"""Compare hand-paired landmarks. No audio is read or modified."""
from fractions import Fraction
import json
import sys


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def timeline(samples, hz, length):
    require(type(hz) is int and hz > 0, "positive integer sample rate required")
    require(isinstance(samples, list) and len(samples) == length, "unpaired markers")
    require(all(type(x) is int and x >= 0 for x in samples), "invalid sample index")
    require(all(a < b for a, b in zip(samples, samples[1:])), "non-increasing markers")
    return [Fraction(1000 * x, hz) for x in samples]


def diagnose(names, ref, dub, budget):
    errors = [b - a for a, b in zip(ref, dub)]
    lo, hi = min(errors), max(errors)
    report = {"errors_ms": [str(x) for x in errors]}
    if max(abs(lo), abs(hi)) <= budget:
        return dict(report, rule="anchorcheck", decision="KEEP")
    if hi - lo <= budget:
        return dict(report, rule="shiftcheck", decision="PREVIEW_SHIFT",
                    shift_ms=str(-(hi + lo) / 2))
    slope = (errors[-1] - errors[0]) / (ref[-1] - ref[0])
    residuals = [e - errors[0] - slope * (t - ref[0]) for t, e in zip(ref, errors)]
    i = max(range(1, len(ref) - 1), key=lambda j: abs(residuals[j]))
    report.update(rule="bendcheck", marker=names[i], residual_ms=str(residuals[i]))
    if abs(residuals[i]) > budget:
        return dict(report, decision="INSPECT_EDIT", inspect_span=[names[i-1], names[i+1]])
    return dict(report, decision="CHECK_CLOCK", slope_ppm=str(slope * 1000000))


def inspect(data):
    names, budget = data["markers"], data["tolerance_ms"]
    require(isinstance(names, list) and len(names) >= 3 and
            all(isinstance(s, str) and s.strip() == s and s for s in names) and
            len(set(names)) == len(names), "need at least three distinct named landmarks")
    require(type(budget) is int and budget >= 0, "invalid timing budget")
    require(isinstance(data["takes"], dict) and data["takes"], "no takes")
    ref = timeline(data["reference"], data["reference_hz"], len(names))
    return {name: diagnose(names, ref, timeline(track, data["dub_hz"], len(names)), budget)
            for name, track in data["takes"].items()}


if __name__ == "__main__":
    try:
        with open(sys.argv[1], encoding="utf8") as source:
            print(json.dumps(inspect(json.load(source)), indent=2))
    except (OSError, IndexError, KeyError, TypeError, ValueError) as exc:
        sys.exit(f"Invalid session ({exc}). Usage: python3 slatecheck.py session.json")
