"""Replay the two books' histories, or the Arena inputs from the review."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from collections import Counter


def require(condition, message):
    if not condition:
        sys.exit(message)


def digest(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def histories(src, tmp):
    """Regenerate the exact files. The paper handles all PluPlu permutations."""
    book = src / "blean-book"
    suite = book / "tests/test_sets.py"
    require(digest(suite) == "8a6316ddad78cf01a14b8d6a81c2414e86bce7ca7f723dedcc2b16d1a9c415ef",
            "Use blean-book at 85a8cd9")
    gen = runpy.run_path(str(suite))
    bases = {v: gen["toolchain"](v) for v in ("37", "38")}
    manifest = book / "guide/data/pairs.json"
    require(digest(manifest) == "d6df82daadff9d74b885d121862b433db061cf2a0768c8546a37f28bb4b81e28",
            "BLean manifest changed")
    for version, rule, mode, sha, code, _ in json.loads(manifest.read_bytes())["cases"]:
        base, stock = bases[version]
        path = tmp / f"b{version}-{rule}-{mode}.ndjson"
        path.write_bytes(gen["make"](base, rule, mode))
        yield path, sha, code, stock

    paper = src / "brattle/papers/continuous-proving-ii/evidence"
    generator = tmp / "left_out.py"
    generator.write_bytes(subprocess.check_output(
        ["git", "-C", src / "pluplu-book", "show", "fd9ab824c56edc3653cc83d14065b7948fafc4b4:tests/left_out.py"]))
    pairs = tmp / "pairs"
    subprocess.run([sys.executable, "-B", paper / "replay.py", "generate", pairs, generator], check=True)
    with (paper / "replay.csv").open() as data:
        for row in csv.DictReader(data):
            yield pairs / row["file"], row["sha256"], int(row["expected"]), bases["38"][1]


def run(args, timeout=60):
    env = {k: v for k, v in os.environ.items() if not k.startswith("LEANOX_")}
    p = subprocess.run(args, env=env, capture_output=True, text=True, errors="replace", timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def compare(binary, src, tmp):
    seen = set()
    differences = Counter()
    for path, sha, expected, stock in histories(src, tmp):
        require(path.name not in seen and digest(path) == sha, f"Duplicate or changed case {path}")
        seen.add(path.name)
        require(stock, "Install Lean 4.37.0 and 4.38.0-rc1, or set LEAN_437 and LEAN_438")
        rc, out = run([stock, "--from-export", path])
        ref = re.search(r"while replaying declaration '([^']+)'", out)
        require(rc == expected and ("Lean default kernel accepts" in out if rc == 0 else ref),
                f"Stock Lean differed from the manifest on {path.name}\n{out}")
        for jobs in ("1", "8"):
            code, log = run([binary, "check", "-j", jobs, path])
            err = re.search(r"\(export line \d+\): ([^:]+):", log)
            require(code in (0, 1) and " declarations, " in log and "exhausted" not in log
                    and (" 0 errors," in log if code == 0 else err),
                    f"No kernel verdict at -j {jobs} on {path.name}\n{log}")
            if code != expected or (code and err[1] != ref[1]):
                reason = "first failure" if code == expected else "accepted" if code == 0 else "rejected"
                differences[jobs, reason] += 1
                print(path.name, jobs, reason, "stock", ref[1] if ref else "-", "LeanOx", err[1] if err else "-")
    require(len(seen) == 614, f"Expected 614 histories, saw {len(seen)}")
    print(len(seen), "histories at 1 and 8 workers", dict(differences))
    return bool(differences)


def arena(binary, roots):
    """Check exit codes as the Arena does. Also surface resource diagnostics."""
    counts = Counter()
    seen = set()
    failed = False
    with Path(__file__).with_name("arena.csv").open() as data:
        for row in csv.DictReader(data):
            name, want = row["test"], row["outcome"]
            paths = [root / (name + ".ndjson") for root in roots]
            path = next((p for p in paths if p.is_file() and digest(p) == row["sha256"]), None)
            require(path and name not in seen, f"Missing, duplicate or changed case {name}")
            seen.add(name)
            code, log = run([binary, "check", "-j", "8", path], int(row["timeout"]))
            counts[want, code] += 1
            ok = code in {"accept": (0,), "reject": (1,), "either": (0, 1)}[want]
            # A rejection can hide a later failure to finish checking.
            if not ok or "exhausted" in log or "numeral budget" in log:
                print(name, want, code, log, flush=True)
                failed = True
    require(len(seen) == 514, f"Expected 514 Arena inputs, saw {len(seen)}")
    print(dict(counts))
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--src", type=Path, default=Path(".."), help="parent of the book and paper trees")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--arena", type=Path, nargs="+", help="instead replay the board from these test roots")
    mode.add_argument("--save-cases", type=Path, help="keep the generated histories in a new directory")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    print("LeanOx", binary, digest(binary), flush=True)
    if args.arena:
        sys.exit(int(arena(binary, args.arena)))
    if args.save_cases:
        args.save_cases.mkdir()
        sys.exit(int(compare(binary, args.src, args.save_cases)))
    with tempfile.TemporaryDirectory() as tmp:
        sys.exit(int(compare(binary, args.src, Path(tmp))))
