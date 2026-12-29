"""Local Audacity point labels -> verified advice and a review track. No audio."""
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import proof
from slatecheck import inspect, require

US = 1_000_000


def micros(field):
    require(re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", field),
            "use nonnegative seconds with at most six decimal places")
    whole, _, part = field.partition(".")
    return int(whole) * US + int(part.ljust(6, "0"))


def seconds(t):
    return f"{t // US}.{t % US:06d}"


def points(path):
    marks = []
    with path.open(encoding="utf-8-sig") as f:
        for n, line in enumerate(f, 1):
            fields = line.rstrip("\n").split("\t")
            require(len(fields) == 3, f"line {n}: expected start, end and name")
            start, end, name = fields
            t = micros(start)
            require(t == micros(end), f"line {n}: point labels only")
            require(name.isprintable() and name.strip() == name and name,
                    f"line {n}: invalid marker name")
            marks.append((name, t))
    return marks


def pair(reference, dub, budget):
    a, b = points(reference), points(dub)
    names = [k for k, _ in a]
    require(names == [k for k, _ in b], "names or order differ between tracks")
    # Ticks are exported microseconds, not samples at an assumed audio rate.
    session = dict(markers=names, tolerance_ms=budget, reference_hz=US, dub_hz=US,
                   reference=[t for _, t in a], takes={"dub": [t for _, t in b]})
    inspect(session)  # reject unordered times, duplicates or bad budgets before MCP
    return session


def track(session, row):
    """Return a region on the dub clock, with an extra point for a local edit."""
    ticks = session["takes"]["dub"]
    action = row["decision"]
    rule = row["rule"]
    tag = row["verified_query"]["bundleSha256"].split("-", 1)[1][:12]
    line = f"{action} [{rule} {tag}]"
    if action == "INSPECT_EDIT":
        i = session["markers"].index(row["marker"])
        at = seconds(ticks[i])
        return (f"{seconds(ticks[i-1])}\t{seconds(ticks[i+1])}\t{line}\n"
                f"{at}\t{at}\tMarker {i+1} | residual {row['residual_ms']} ms\n")
    if action == "PREVIEW_SHIFT":
        line += f" | preview {row['shift_ms']} ms"
    elif action == "CHECK_CLOCK":
        line += f" | {row['slope_ppm']} ppm"
    else:
        require(action == "KEEP", "unknown action")
    return f"{seconds(ticks[0])}\t{seconds(ticks[-1])}\t{line}\n"


def export(session, destination):
    require(not destination.exists(), "choose a new output folder")
    with TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        proof.verify(home, proof.PACK)
        fresh = home / "fresh"
        fresh.mkdir()
        notes = proof.collect(home, proof.PACK, fresh)
        report = proof.explain_data(session, notes)
        text = track(session, report["dub"])
    destination.mkdir(mode=0o700)
    proof.save(destination / "report.json", report)
    (destination / "review.txt").write_text(text, encoding="utf8")
    print(text, end="")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference", type=Path)
    cli.add_argument("dub", type=Path)
    cli.add_argument("--budget-ms", type=int, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        export(pair(args.reference, args.dub, args.budget_ms), args.out)
    except (ValueError, OSError, RuntimeError) as exc:
        cli.error(str(exc))
