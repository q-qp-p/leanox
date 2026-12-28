"""Inductive types that take the names of Lean's argument markers.

For Lean `outParam T` is T. Its kernel, and ours, erases outParam,
semiOutParam, optParam and autoParam by name from the types of variables a
recursor binds. A file may declare such a name as a type of its own, with
no constructors. If a variable were then taken to have the erased type,
its recursor would prove False from anything.

Each file has a recursor with the erased type in one place: the major
premise of the marker itself, or a field, parameter or index of another
type C. All must be refused. The same under a name that means nothing is
right with the type left whole, which shows that the files are well made."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile

MARKERS = {"outParam": 1, "semiOutParam": 1, "optParam": 2, "autoParam": 2}
PLACES = ("major", "field", "parameter", "index")


class Export:
    def __init__(self, format):
        self.lines = [{"meta": {"exporter": {"name": "lean4export", "version": format},
                                "format": {"version": format},
                                "lean": {"githash": "", "version": "4.37.0"}}}]
        self.renovated = format == "3.2.0"
        self.names, self.levels, self.exprs = {"": 0}, {0: 0}, {}

    def name(self, s):
        if s not in self.names:
            prefix, _, part = s.rpartition(".")
            prefix = self.name(prefix)
            self.names[s] = len(self.names)
            self.lines.append({"in": self.names[s], "str": {"pre": prefix, "str": part}})
        return self.names[s]

    def level(self, u):
        if u not in self.levels:
            record = {"param": self.name(u)} if isinstance(u, str) else {"succ": self.level(u - 1)}
            self.levels[u] = len(self.levels)
            self.lines.append({"il": self.levels[u], **record})
        return self.levels[u]

    def expr(self, kind, value):
        key = json.dumps([kind, value], sort_keys=True)
        if key not in self.exprs:
            self.exprs[key] = len(self.exprs)
            self.lines.append({"ie": self.exprs[key], kind: value})
        return self.exprs[key]

    def sort(self, u):
        return self.expr("sort", self.level(u))

    def const(self, s):
        return self.expr("const", {"name": self.name(s), "us": []})

    def var(self, i):
        return self.expr("bvar", i)

    def app(self, f, *args):
        for x in args:
            f = self.expr("app", {"fn": f, "arg": x})
        return f

    def bind(self, kind, types, body):
        for ty in reversed(types):
            body = self.expr(kind, {"binderInfo": "default", "name": self.name("x"),
                                    "type": ty, "body": body})
        return body

    def pi(self, types, body):
        return self.bind("forallE", types, body)

    def lam(self, types, body):
        return self.bind("lam", types, body)

    def inductive(self, s, ty, recursor, params=0, indices=0, ctor=None):
        """[ctor] is the constructor's type, its fields and its rule."""
        me, mk, rec = self.name(s), self.name(s + ".mk"), self.name(s + ".rec")
        common = {"isUnsafe": False, "numParams": params}
        ctors, rules = [], []
        if ctor:
            ctor_ty, fields, rhs = ctor
            ctors = [{**common, "cidx": 0, "induct": me, "levelParams": [], "name": mk,
                      "numFields": fields, "type": ctor_ty}]
            rules = [{"ctor": mk, "nfields": fields, "rhs": rhs}]
        says = {"hasEta": False, "hasLargeElim": True, "hasProjections": False,
                "isImpredicative": False, "isK": False} if self.renovated else {}
        self.lines.append({"inductive": {
            "types": [{**common, **says, "all": [me], "ctors": [mk] if ctor else [], "isRec": False,
                       "isReflexive": False, "levelParams": [], "name": me, "numIndices": indices,
                       "numNested": 0, "type": ty}],
            "ctors": ctors,
            "recs": [{**common, "all": [me], "k": False, "levelParams": [self.name("u")], "name": rec,
                      "numIndices": indices, "numMinors": len(ctors), "numMotives": 1,
                      "rules": rules, "type": recursor}]}})


def build(marker, arity, place, erased, format):
    x = Export(format)
    type_, sort_u, v = x.sort(1), x.sort("u"), x.var
    # Unit, for the marker's arguments.
    unit, star = x.const("Unit"), x.const("Unit.mk")
    motive = x.pi([unit], sort_u)
    x.inductive("Unit", type_, x.pi([motive, x.app(v(0), star), unit], x.app(v(2), v(0))),
                ctor=(unit, 0, x.lam([motive, x.app(v(0), star)], v(0))))
    # The marker: Type -> Type, or Type -> Unit -> Type, with no constructors.
    params = [type_, unit][:arity]
    applied = lambda up: x.app(x.const(marker), *(v(up + i) for i in reversed(range(arity))))
    major = v(arity) if erased and place == "major" else applied(1)
    x.inductive(marker, x.pi(params, type_),
                x.pi(params + [x.pi([applied(0)], sort_u), major], x.app(v(1), v(0))), params=arity)
    if place == "major":
        return x
    whole = x.app(x.const(marker), *[unit, star][:arity])
    bound = unit if erased else whole
    c = x.const("C")
    if place == "field":
        motive = x.pi([c], sort_u)
        minor = x.pi([bound], x.app(v(1), x.app(x.const("C.mk"), v(0))))
        x.inductive("C", type_, x.pi([motive, minor, c], x.app(v(2), v(0))),
                    ctor=(x.pi([whole], c), 1, x.lam([motive, minor, bound], x.app(v(1), v(0)))))
    elif place == "parameter":
        x.inductive("C", x.pi([whole], type_),
                    x.pi([bound, x.pi([x.app(c, v(0))], sort_u), x.app(c, v(1))], x.app(v(1), v(0))),
                    params=1)
    else:
        motive = x.pi([bound, x.app(c, v(0))], sort_u)
        x.inductive("C", x.pi([whole], type_),
                    x.pi([motive, bound, x.app(c, v(0))], x.app(v(2), v(1), v(0))), indices=1)
    return x


def main(leanox):
    wrong = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.ndjson"

        def expect(accepted, *case):
            path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in build(*case).lines))
            r = subprocess.run([leanox, "check", "-j", "1", path], capture_output=True, text=True)
            if r.returncode != (0 if accepted else 1):
                wrong.append((case, r.returncode, r.stdout + r.stderr))

        for format, place in itertools.product(("3.1.0", "3.2.0"), PLACES):
            for marker, arity in MARKERS.items():
                expect(False, marker, arity, place, True, format)
            for arity in (1, 2):
                expect(False, "someParam", arity, place, True, format)
                expect(True, "someParam", arity, place, False, format)
    for case, code, output in wrong:
        print(case, "exit", code, output, sep="\n", file=sys.stderr)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
