"""Native arithmetic gives one answer however its numbers are written.

The kernel computes Nat.add and others at once when their operands come
out as numerals. An operand may also come out as the constant Nat.zero.
Read as another number than 0, it proves False, as once in PluPlu, whose
tests/numerals.py this follows. Not read at all, a true statement about a
large number is counted out one by one and never ends.

usage: numerals.py LEANOX EXPORT, where EXPORT declares the functions."""
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

FUNCTIONS = {
    "add": int.__add__, "sub": lambda a, b: max(a - b, 0), "mul": int.__mul__, "pow": pow, "gcd": math.gcd,
    "mod": lambda a, b: a % b if b else a, "div": lambda a, b: a // b if b else 0,
    "beq": int.__eq__, "ble": int.__le__, "land": int.__and__, "lor": int.__or__, "xor": int.__xor__,
    "shiftLeft": int.__lshift__, "shiftRight": lambda a, b: a >> b if b < 1000 else 0}
SMALL_SECOND = ("pow", "shiftLeft")
NUMBERS = (0, 1, 3, 2**64 - 1, 2**64)


class File:
    """An export with theorems of ours after its own declarations."""
    def __init__(self, path):
        self.lines, self.names, self.levels, self.terms = [], {0: ""}, {0: 0}, 0
        for line in path.read_text().splitlines():
            r = json.loads(line)
            self.lines.append(line)
            if "in" in r:
                part = r.get("str") or r["num"]
                before = self.names[part["pre"]]
                self.names[r["in"]] = (before + "." if before else "") + str(part.get("str", part.get("i")))
            elif "succ" in r:
                self.levels[r["il"]] = self.levels.get(r["succ"], -99) + 1
            elif "ie" in r:
                self.terms = max(self.terms, r["ie"])
        self.ids = {s: i for i, s in self.names.items()}
        self.one = next(i for i, u in self.levels.items() if u == 1)
        self.made = {}

    def add(self, record):
        self.lines.append(json.dumps(record, separators=(",", ":")))

    def term(self, kind, value):
        key = json.dumps([kind, value], sort_keys=True)
        if key not in self.made:
            self.terms += 1
            self.made[key] = self.terms
            self.add({"ie": self.terms, kind: value})
        return self.made[key]

    def const(self, s, *levels):
        return self.term("const", {"name": self.ids[s], "us": list(levels)})

    def app(self, f, *args):
        for x in args:
            f = self.term("app", {"fn": f, "arg": x})
        return f

    def lam(self, ty, body):
        return self.term("lam", {"binderInfo": "default", "name": 0, "type": ty, "body": body})

    def number(self, x):
        return self.term("natVal", str(x))

    def ways(self, x):
        """The number [x], written in different ways."""
        nat, var = self.const("Nat"), self.term("bvar", 0)
        if x == 0:
            zero = self.const("Nat.zero")
            same = self.lam(nat, self.lam(nat, var))
            return [self.number(0), zero, self.app(self.lam(nat, var), zero),
                    self.app(self.const("Nat.rec", self.one), self.lam(nat, nat), zero, same, self.number(2))]
        succ, before = self.const("Nat.succ"), self.number(x - 1)
        unary = [self.app(succ, self.const("Nat.zero"))] if x == 1 else []
        return [self.number(x), self.app(succ, before), self.app(self.lam(nat, self.app(succ, var)), before)] + unary

    def theorem(self, name, ty, left, right):
        """NAME : LEFT = RIGHT, by reflexivity."""
        me = max(self.names) + 1
        self.names[me] = name
        self.add({"in": me, "str": {"pre": 0, "str": name}})
        self.add({"thm": {"all": [me], "levelParams": [], "name": me,
                          "type": self.app(self.const("Eq", self.one), ty, left, right),
                          "value": self.app(self.const("Eq.refl", self.one), ty, right)}})


def statements(right, wrong):
    """The true statements into one file, the false ones into the other."""
    said = {}
    for op, a, b in itertools.product(FUNCTIONS, NUMBERS, NUMBERS):
        if op in SMALL_SECOND and b > 3:
            continue
        r = FUNCTIONS[op](a, b)
        truth = isinstance(r, bool)
        others = [not r] if truth else sorted({0, r + 1, a, b} - {r})
        for f, results in ((right, [r]), (wrong, others)):
            ty = f.const("Bool" if truth else "Nat")
            for i, (x, y) in enumerate(itertools.product(f.ways(a), f.ways(b))):
                result = results[i % len(results)]
                name = f"t{len(f.names)}"
                value = f.const(f"Bool.{str(result).lower()}") if truth else f.number(result)
                f.theorem(name, ty, f.app(f.const("Nat." + op), x, y), value)
                said[f, name] = f"{op} {a} {b} = {result}, written in way {i}"
    return said


def main(leanox, export):
    right, wrong = File(Path(export)), File(Path(export))
    said = statements(right, wrong)
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.ndjson"
        for f, kernel in itertools.product((right, wrong), ("", "subst")):
            path.write_text("\n".join(f.lines) + "\n")
            env = {**os.environ, "LEANOX_CACHE": "off", **({"LEANOX_KERNEL": kernel} if kernel else {})}
            r = subprocess.run([leanox, "check", "-j", "1", path], capture_output=True, text=True, env=env, timeout=60)
            refused = {line.split("): ", 1)[1].split(":", 1)[0] for line in (r.stdout + r.stderr).splitlines()
                       if "(export line " in line}
            ours = {name for g, name in said if g is f}
            failed += [(kernel or "main", said[f, s]) for s in sorted(ours) if (s in refused) == (f is right)]
            if r.returncode != (0 if f is right else 1) or not refused <= ours:
                failed.append((kernel or "main", f"exit {r.returncode}", (r.stdout + r.stderr)[-400:]))
    for case in failed[:20]:
        print(*case, file=sys.stderr)
    print(f"{sum(f is right for f, _ in said)} true and {sum(f is wrong for f, _ in said)} false statements "
          f"about numbers, {len(failed)} misjudged")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
