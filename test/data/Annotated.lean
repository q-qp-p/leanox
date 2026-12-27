import Lean
/-! Lean 4.37 lets a proposition with one constructor eliminate into
every universe if each field that is data appears bare among the
arguments of the constructor's result. Under an annotation it does not,
and the recursor is the weak one. -/
open Lean Meta

def note (e : Expr) : Expr := .mdata (KVMap.empty.insert `noindex true) e

/-- `inductive name : Nat → Nat → Prop | mk (a b : Nat) : name (f a) (g b)` -/
def family (name : Name) (f g : Expr → Expr) (whole : Expr → Expr := id) : MetaM Unit := do
  let nat := mkConst ``Nat
  let type ← mkArrow nat (← mkArrow nat (mkSort .zero))
  let result := whole (mkApp2 (mkConst name) (f (.bvar 1)) (g (.bvar 0)))
  let ctor := .forallE `a nat (.forallE `b nat result .default) .default
  let decl := .inductDecl [] 0 [{ name, type, ctors := [{ name := name ++ `mk, type := ctor }] }] false
  match (← getEnv).addDeclCore 0 0 decl none with
  | .ok env => setEnv env; logInfo m!"{name}: {(env.find? (name ++ `rec)).get!.levelParams}"
  | .error e => logInfo m!"{name}: refused {(e.toMessageData {})}"

run_meta family `Bare id id
run_meta family `First note id
run_meta family `Last id note
run_meta family `Both note note
run_meta family `Twice (note ∘ note) id
run_meta family `Whole id id note
