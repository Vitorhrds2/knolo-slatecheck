"""Local Audacity point labels -> verified advice and a review track. No audio."""
import argparse
import hashlib
import json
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


def fingerprint(session):
    """Bind normalized point names, both clocks and tolerance locally."""
    data = json.dumps(session, sort_keys=True, separators=(",", ":")).encode("ascii")
    return (hashlib.sha256(b"slatecheck-labels-v1\0" + data).hexdigest() + "\n").encode("ascii")


def render(session):
    with TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        proof.verify(home, proof.PACK)
        fresh = home / "fresh"
        fresh.mkdir()
        notes = proof.collect(home, proof.PACK, fresh)
        report = proof.explain_data(session, notes)
    return {"report.json": (json.dumps(report, indent=2) + "\n").encode("utf8"),
            "review.txt": track(session, report["dub"]).encode("utf8")}


def export(session, destination):
    require(not destination.exists(), "choose a new output folder")
    files = render(session)
    destination.mkdir(mode=0o700)
    for name, data in files.items():
        (destination / name).write_bytes(data)
    (destination / "session.sha256").write_bytes(fingerprint(session))
    print(files["review.txt"].decode("utf8"), end="")


def compare(path, expected):
    require(not path.is_symlink() and path.is_file(), f"{path.name}: need a regular file")
    with path.open("rb") as f:
        require(f.read(len(expected) + 1) == expected,
                f"{path.name}: mismatch, check the inputs and export a fresh review")


def check_review(session, folder):
    """Reject stale inputs cheaply, then reproduce both outputs from the pinned pack."""
    compare(folder / "session.sha256", fingerprint(session))
    for name, data in render(session).items():
        compare(folder / name, data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference", type=Path)
    cli.add_argument("dub", type=Path)
    cli.add_argument("--budget-ms", type=int, required=True)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="write a fresh review directory")
    mode.add_argument("--check", type=Path, help="replay and check an existing review, read-only")
    args = cli.parse_args()
    try:
        session = pair(args.reference, args.dub, args.budget_ms)
        if args.check:
            check_review(session, args.check)
            print("Match: label session, verified report and review track.")
        else:
            export(session, args.out)
    except (ValueError, OSError, RuntimeError) as exc:
        cli.error(str(exc))
