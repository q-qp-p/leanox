"""One member of a mutual block says an index is a parameter.

    inductive PA : Type 1 | mk
    inductive PB : Type -> Type 1 | mk (b : Type) (h : b) : PB Prop

PB has an index. Told that it is a parameter, a kernel that believes it
types the field h of x : PB Prop as Prop, though it may be anything: that
gave Lean's leanchecker a proof of False (lean4 #16730). Each file tells
the lie in some of the places that can tell it. All must be refused, with
and without a projection that uses it. The honest block is right, and the
projection from it is wrong."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from marker_names import Export

PLACES = ("type", "constructor", "recursor")


def block(x, lies):
    """The block, with PB's index called a parameter in the places [lies]."""
    type_, prop, sort_u, v = x.sort(1), x.sort(0), x.sort("u"), x.var
    pa, pb, a, b = (x.const(s) for s in ("PA", "PB", "PA.mk", "PB.mk"))
    motives = [x.pi([pa], sort_u), x.pi([type_, x.app(pb, v(0))], sort_u)]
    minors = [x.app(v(1), a), x.pi([type_, v(0)], x.app(v(3), prop, x.app(b, v(1), v(0))))]
    before = motives + minors
    pb_ty, b_ty = x.pi([type_], x.sort(2)), x.pi([type_, v(0)], x.app(pb, prop))
    pa_rec = x.pi(before + [pa], x.app(v(4), v(0)))
    pb_rec = x.pi(before + [type_, x.app(pb, v(0))], x.app(v(4), v(1), v(0)))
    names = [x.name("PA"), x.name("PB")]
    says = {"hasEta": False, "hasLargeElim": True, "isImpredicative": False,
            "isK": False} if x.renovated else {}

    def numbers(place, fields=None):
        p = int(place in lies)
        return {"numParams": p, **({"numIndices": 1 - p} if fields is None else {"numFields": fields - p})}

    def member(s, ty, projections, numbers):
        flags = {**says, "hasProjections": projections} if x.renovated else {}
        return {**flags, "all": names, "ctors": [x.name(s + ".mk")], "isRec": False, "isReflexive": False,
                "isUnsafe": False, "levelParams": [], "name": x.name(s), "numNested": 0, "type": ty, **numbers}

    def constructor(s, ty, numbers):
        return {"cidx": 0, "induct": x.name(s), "isUnsafe": False, "levelParams": [],
                "name": x.name(s + ".mk"), "type": ty, **numbers}

    def recursor(s, ty, rhs, fields, numbers):
        return {"all": names, "isUnsafe": False, "k": False, "levelParams": [x.name("u")],
                "name": x.name(s + ".rec"), "numMinors": 2, "numMotives": 2, "type": ty,
                "rules": [{"ctor": x.name(s + ".mk"), "nfields": fields, "rhs": rhs}], **numbers}

    none = {"numParams": 0, "numIndices": 0}
    x.lines.append({"inductive": {
        "types": [member("PA", x.sort(2), True, none), member("PB", pb_ty, False, numbers("type"))],
        "ctors": [constructor("PA", pa, {"numParams": 0, "numFields": 0}),
                  constructor("PB", b_ty, numbers("constructor", 2))],
        "recs": [recursor("PA", pa_rec, x.lam(before, v(1)), 0, none),
                 recursor("PB", pb_rec, x.lam(before + [type_, v(0)], x.app(v(2), v(1), v(0))),
                          2, numbers("recursor"))]}})


def unit(x):
    """Unit : Type, for a field to have a value."""
    ty, star = x.const("Unit"), x.const("Unit.mk")
    before = [x.pi([ty], x.sort("u")), x.app(x.var(0), star)]
    x.inductive("Unit", x.sort(1), x.pi(before + [ty], x.app(x.var(2), x.var(0))),
                ctor=(ty, 0, x.lam(before, x.var(0))))


def definition(x, s, ty, value):
    me = x.name(s)
    x.lines.append({"def": {"all": [me], "hints": "abbrev", "levelParams": [], "name": me,
                            "safety": "safe", "type": ty, "value": value}})


def build(format, lies, field):
    x = Export(format)
    unit(x)
    block(x, lies)
    definition(x, "x", x.app(x.const("PB"), x.sort(0)), x.app(x.const("PB.mk"), x.const("Unit"), x.const("Unit.mk")))
    if field is not None:
        # Under the lie, field 0 of x is h : Prop. Its value is Unit.mk.
        definition(x, "wrong", x.sort(0), x.expr("proj", {"typeName": x.name("PB"), "idx": field, "struct": x.const("x")}))
    return x


def main(leanox):
    wrong, cases = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.ndjson"
        subsets = [s for n in range(4) for s in itertools.combinations(PLACES, n)]
        for format, lies, field, kernel in itertools.product(("3.1.0", "3.2.0"), subsets, (None, 0, 1), ("", "subst")):
            path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in build(format, lies, field).lines))
            r = subprocess.run([leanox, "check", "-j", "1", path], capture_output=True, text=True,
                               env={"LEANOX_CACHE": "off", **({"LEANOX_KERNEL": kernel} if kernel else {})})
            cases += 1
            if r.returncode != (0 if not lies and field is None else 1):
                wrong.append(((format, lies, field, kernel), r.returncode, r.stdout + r.stderr))
    for case, code, output in wrong:
        print(case, "exit", code, output, sep="\n", file=sys.stderr)
    print(f"{cases} blocks, {len(wrong)} with the wrong verdict")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
