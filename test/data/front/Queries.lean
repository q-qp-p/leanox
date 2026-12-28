import Lean.Meta.Check
import Lean.Elab.Command

open Lean Meta

def duplicate {α : Type} (x : α) := (x, x)

run_meta do
  withLocalDeclD `n (mkConst ``Nat) fun n => do
    let e := mkApp2 (mkConst ``duplicate) (mkConst ``Nat) n
    checkWithKernel e
    let env ← getEnv
    let lctx ← getLCtx
    let .ok ty := Kernel.check env lctx e | throwError "check failed"
    let .ok v := Kernel.whnf env lctx e | throwError "whnf failed"
    let .ok true := Kernel.isDefEq env lctx e v | throwError "conversion failed"
    logInfo m!"{v} : {ty}"
    -- Rebuilding an id preserves the local. Reusing its user name does not.
    let id := n.fvarId!.name
    let same := mkFVar ⟨id.updatePrefix id.getPrefix⟩
    let .ok true := Kernel.isDefEq env lctx n same | throwError "lost local identity"
    withLocalDeclD `n (mkConst ``Nat) fun other => do
      let .ok false := Kernel.isDefEq env (← getLCtx) same other
        | throwError "confused distinct locals"
      let m ← mkFreshExprMVar (mkConst ``Nat)
      unless ← isDefEq m same do throwError "failed to assign local"
      unless (← instantiateMVars m) == n do throwError "wrong assignment"
    let .ok bytes := Kernel.whnf env lctx (mkProj ``String 0 (mkStrLit "ab"))
      | throwError "string projection failed"
    logInfo m!"{bytes}"

#eval duplicate 7

-- The inferred type is observable syntax, including the let telescope
-- on which a dependent result relies. Dead lets must disappear.
run_meta do
  let env ← getEnv
  let nat := mkConst ``Nat
  let use := mkApp2 (mkConst ``Eq.refl [Level.one]) nat (.bvar 1)
  let body := Expr.letE `copy nat (.bvar 0) (.letE `dead nat (mkRawNatLit 4) use false) false
  let f := Expr.lam `x nat (.letE `index nat (.bvar 0) body true) .implicit
  let .ok ty := Kernel.check env {} f | throwError "dependent let failed"
  logInfo m!"{ty}"
  let .forallE `x _ (.letE `index _ _ (.letE `copy _ _ _ false) false) .implicit := ty
    | throwError "wrong let names, visibility or dependencies"
  -- The declared type of 'v' reduces to Nat without using 'u'.
  let constTy := mkApp (.lam `a nat nat .default) (.bvar 0)
  let g := Expr.letE `u nat (mkRawNatLit 3)
    (.letE `v constTy (.bvar 0) (.bvar 0) false) false
  let .ok (.const ``Nat []) := Kernel.check env {} g | throwError "retained dead dependency"
  withLocalDeclD `x nat fun x => do
    let lctx ← getLCtx
    let add := mkApp2 (mkConst ``Nat.add) x
    let .ok v := Kernel.whnf env lctx (add (mkRawNatLit 2)) | throwError "sum stuck"
    logInfo m!"{v}"
    let .ok _ := Kernel.whnf env {} x | throwError "looked up neutral variable"
    let .error _ := Kernel.whnf env {} (add x) | throwError "missed unknown recursor major"
