"""Build in a disposable home. Only explicitly selected public notes enter Knolo."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from slatecheck import inspect, require

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "node_modules/.bin"
PACK = ROOT / "evidence"
QUERIES = {"anchorcheck": "decoded sample", "shiftcheck": "constant move",
           "bendcheck": "interpolate endpoints"}


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(home, tool, *args, reject=False):
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "NODE_OPTIONS": "--max-old-space-size=512"}
    p = sp.run([BIN / tool, *args], cwd=home, env=env, capture_output=True,
               text=True, timeout=30)
    if (p.returncode == 0) == reject:
        raise RuntimeError(f"{tool} {args} unexpected exit {p.returncode}: {p.stderr[:500]}")
    return p.stdout


def query(config):
    with sp.Popen([BIN / "knolo-mcp", "--config", config], stdin=sp.PIPE,
                  stdout=sp.PIPE, text=True) as server:
        def rpc(i, method, params):
            message = dict(jsonrpc="2.0", method=method, params=params)
            if i is not None:
                message["id"] = i
            server.stdin.write(json.dumps(message) + "\n")
            server.stdin.flush()
            if i is None:
                return
            for line in server.stdout:
                reply = json.loads(line)
                if reply.get("id") == i:
                    require("error" not in reply, str(reply))
                    return reply["result"]
            raise RuntimeError("MCP closed before replying")

        try:
            rpc(1, "initialize", dict(protocolVersion="2025-11-25", capabilities={},
                                      clientInfo=dict(name="slatecheck", version="1.0.0")))
            rpc(None, "notifications/initialized", {})
            for i, (key, question) in enumerate(QUERIES.items(), 2):
                reply = rpc(i, "tools/call", dict(name="knolo_search",
                            arguments=dict(query=question, imageIds=["skills"])))
                require(not reply.get("isError"), str(reply)[:400])
                data = reply["structuredContent"]
                hit = data["hits"][0]
                require(hit["imageId"] == "skills" and key in hit["excerpt"].lower(), str(hit))
                item = rpc(100 + i, "tools/call", dict(name="knolo_get",
                           arguments={k: hit[k] for k in ("imageId", "objectId", "stateRoot")}))
                content = item["structuredContent"]["content"]
                note = (ROOT / "skills" / key / "SKILL.md").read_text(encoding="utf8")
                require(note.split("---", 2)[-1].strip() in content, f"source mismatch: {key}")
                print(json.dumps([key, data["receipts"][0]["receiptId"], hit["objectId"], content]))
        finally:
            server.terminate()


def build(home, out):
    cfg = home / "box.json"
    for key in QUERIES:
        dest = home / "skills" / key
        dest.mkdir(parents=True)
        shutil.copyfile(ROOT / "skills" / key / "SKILL.md", dest / "SKILL.md")
    (home / "empty").mkdir()
    run(home, "knolo-box", "init", "--config", cfg, "--skills", home / "skills",
        "--managed-skills", home / "empty", "--agent", "slatecheck")
    run(home, "knolo-box", "build", "--config", cfg)
    run(home, "knolo-box", "export", "--config", cfg, "--out", out, "--license", "Apache-2.0")
    report = load(out / "export-report.json")
    require(report["ok"] and not report["overrides"] and not report["findings"], "unsafe export")
    report["images"][0]["path"] = "skills.v5"
    save(out / "export-report.json", report)
    box = home / ".knolo/box"
    mount = load(box / "knolo-mcp-shared.json")["mounts"][0]
    require(mount["principal"] == "box:reader", "reader policy expected")
    save(out / "pin.json", {k: mount[k] for k in ("sha256", "stateRoot")})
    shutil.copyfile(box / "policy.json", out / "policy.json")


def collect(home, source, out):
    pin = load(source / "pin.json")
    image = source / "skills.v5"
    require(sha(image) == pin["sha256"], "wrong image")
    cfg = home / "reader.json"
    mount = dict(id="skills", path=str(image), policyPath=str(source / "policy.json"),
                 agents=["reviewer"], principal="box:reader", **pin)
    save(cfg, dict(agentId="reviewer", grokHome=str(home / ".grok"),
                   auditDir=str(home / "audit"), mounts=[mount]))
    p = sp.run([sys.executable, ROOT / "proof.py", "_query", cfg], cwd=home,
               env={"HOME": str(home), "PATH": os.environ["PATH"],
                    "NODE_OPTIONS": "--max-old-space-size=512"}, stdout=sp.PIPE,
               text=True, check=True, timeout=35)
    retrieved = {}
    for line in p.stdout.splitlines():
        key, receipt, hit, content = json.loads(line)
        retrieved[key] = content
        print("MCP search + get:", key, hit, file=sys.stderr)
        run(home, "knolo", "receipt", "export", receipt, "--config", cfg,
            "--policy", source / "policy.json", "--redact", "--out", out / (key + ".json"))
        check(home, image, out, key, True)
        require(bundle_hit(out, key) == hit, "receipt does not match MCP hit")
        if source == PACK:
            require(bundle_hit(PACK, key) == hit, "different from published result")
    require(retrieved.keys() == QUERIES.keys(), "incomplete MCP run")
    return retrieved


def explain(session, notes):
    return explain_data(load(session), notes)


def explain_data(data, notes):
    report = inspect(data)
    for row in report.values():
        key = row["rule"]
        body = notes[key].split("\n\n# ", 1)[-1]
        section, separator, _ = body.partition("Decision: " + row["decision"])
        require(separator, "no guidance for this decision")
        row["guidance"] = section.strip().split("\n\n")[-1]
        row["verified_query"] = dict(
            question=QUERIES[key], objectId=bundle_hit(PACK, key),
            bundleSha256=load(PACK / (key + ".cite.txt"))["bundleSha256"])
    return report


def check(home, image, out, key, record=False):
    for action in ("verify", "cite"):
        data = run(home, "knolo", "receipt", action, out / (key + ".json"), "--pack", image)
        target = out / (key + "." + action + ".txt")
        if record:
            target.write_text(data, encoding="utf8")
        else:
            require(data == target.read_text(encoding="utf8"), f"output changed: {key} {action}")


def bundle_hit(directory, key):
    bundle = load(directory / (key + ".json"))
    receipt = bundle["receipt"]
    require(bundle["redacted"]["caller"] and receipt["query"] == QUERIES[key], key)
    require(receipt["hitCount"] == 1, "ambiguous policy search")
    return receipt["returned"][0]["objectId"]


def verify(home, source):
    image = source / "skills.v5"
    pin = load(source / "pin.json")
    require(sha(image) == pin["sha256"], "pin mismatch")
    run(home, "knolo", "verify", image)
    report = inspect(load(ROOT / "examples/session.json"))
    require(report == load(ROOT / "examples/report.json"), "unexpected diagnosis")
    for key in QUERIES:
        check(home, image, source, key)
        citation = load(source / (key + ".cite.txt"))
        require(citation["pack"] == dict(byteSha256=pin["sha256"], stateRoot=pin["stateRoot"]),
                "wrong citation pin")
        require(citation["bundleSha256"] == "sha256-" + sha(source / (key + ".json")),
                "wrong bundle")
        notes = (ROOT / "skills" / key / "SKILL.md").read_text(encoding="utf8")
        decisions = [row["decision"] for row in report.values() if row["rule"] == key]
        require(decisions and all("Decision: " + d in notes for d in decisions), "undocumented action")
        print("verified", key, bundle_hit(source, key), "=>", ", ".join(decisions), file=sys.stderr)

    broken = home / "bad.v5"
    raw = bytearray(image.read_bytes())
    raw[len(raw) // 2] ^= 1
    broken.write_bytes(raw)
    original = source / "bendcheck.json"
    changed = home / "bad.json"
    bundle = load(original)
    bundle["receipt"]["queryResult"]["plan"]["textQuery"]["terms"][0]["text"] = "unrelated"
    save(changed, bundle)
    for receipt, pack in [(original, broken), (changed, image)]:
        for action in ("verify", "cite"):
            output = run(home, "knolo", "receipt", action, receipt, "--pack", pack, reject=True)
            if action == "cite":
                require(not output.strip(), "invalid evidence produced a citation")
    print("Rejected a flipped image byte and a changed query plan in both verify and cite.", file=sys.stderr)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "_query":
        query(sys.argv[2])
    elif mode in ("build", "verify", "replay", "rebuild", "explain"):
        with TemporaryDirectory() as d:
            home = Path(d).resolve()
            if mode in ("build", "rebuild"):
                destination = PACK if mode == "build" else home / "rebuilt"
                require(not destination.exists(), "choose a clean destination for a new edition")
                build(home, destination)
                collect(home, destination, destination)
                verify(home, destination)
            else:
                verify(home, PACK)
                if mode in ("replay", "explain"):
                    fresh = home / "fresh"
                    fresh.mkdir()
                    notes = collect(home, PACK, fresh)
                    if mode == "explain":
                        print(json.dumps(explain(Path(sys.argv[2]), notes), indent=2))
    else:
        sys.exit("Choose verify, replay, explain FILE, rebuild or build")
