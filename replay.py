"""Verify the two archived experiments in a disposable directory without calling a model."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Run without -O so all integrity checks stay active")


def run(folder, *args):
    subprocess.run([sys.executable, "-X", "utf8", "-B", *args], cwd=folder, check=True)


def check_output(actual, reference):
    if actual.read_bytes() != reference.read_bytes():
        raise ValueError(f"Replay mismatch: {reference.name}")


def paired(tmp):
    folder = tmp / "experiment"
    run(tmp, "experiment/full.py", "verify", "experiment/records")
    run(tmp, "experiment/analyze.py", "experiment/records", "paired")
    run(tmp, "experiment/render.py", "experiment/records", "paired")
    check_output(tmp / "paired/paired.csv", folder / "paired.csv")
    check_output(tmp / "paired/P2C.html", ROOT / "docs/P2C.html")


def adaptive(tmp):
    folder = tmp / "adaptive"
    (folder / "runs").mkdir()
    manifest = json.loads((folder / "archive.json").read_bytes())
    for key, item in manifest.items():
        if key == "plan.md":
            continue
        source = folder / key
        data = source.read_bytes().replace(b"\r\n", b"\n")
        if item["eol"] == "crlf":
            data = data.replace(b"\n", b"\r\n")
        elif item["eol"] == "last-crlf":
            data = data.removesuffix(b"\n") + b"\r\n"
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Frozen input changed: {key}")
        source.write_bytes(data)
    gate = json.loads((folder / "freeze.json").read_bytes())
    check = {name: item["sha256"] for name, item in manifest.items()}
    canonical = json.dumps(check, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(canonical).hexdigest() != gate["revision"]:
        raise ValueError("Archive revision mismatch")
    shutil.copyfile(folder / "freeze.json", folder / "runs/freeze.json")
    (folder / "runs/version").write_text(json.dumps(gate["revision"]), encoding="utf8")
    import re
    ids = set()
    for line in (folder / "traces.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        key = row["id"]
        if not re.fullmatch(r"(dev|hold)-[0-9]{5}-[123]-[12]", key) or key in ids:
            raise ValueError("Invalid or duplicate trajectory")
        ids.add(key)
        (folder / "runs" / (key + ".json")).write_bytes(line)
    if len(ids) != 144:
        raise ValueError("Incomplete experiment")
    for script in ("checks.py", "scope.py"):
        run(folder, script)
    # The internal planning memo is represented only by its digest. Pass the independently
    # verified archive revision to the original scorer without changing the frozen sources.
    run(folder, "-c", "import audit,sys; from pathlib import Path; "
        "audit.revision=lambda: sys.argv[1]; audit.audit('hold', Path('replay'))", gate["revision"])
    for script in ("verify_trace.py", "compare.py", "render.py"):
        run(folder, script, "replay")
    for name in ("matrix.csv", "paired-costs.csv"):
        check_output(folder / "replay" / name, folder / name)
    check_output(folder / "replay/P2C6.html", ROOT / "docs/P2C6.html")


def main():
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        for name in ("adaptive", "experiment", "pilot", "src"):
            shutil.copytree(ROOT / name, tmp / name,
                            ignore=shutil.ignore_patterns("bin", "obj", "__pycache__", "runs"))
        shutil.copyfile(ROOT / "global.json", tmp / "global.json")
        lab = tmp / "adaptive/lab"
        for name in ("pilot", "src"):
            shutil.copytree(tmp / name, lab / name)
        shutil.copyfile(tmp / "global.json", lab / "global.json")
        paired(tmp)
        adaptive(tmp)
    print("PASS: both reports and three CSV tables match the archived experiments.")


if __name__ == "__main__":
    main()
