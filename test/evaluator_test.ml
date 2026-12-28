(* State that must agree after a normal return, failed probe or reset. *)
open Leanox
open Env
open Term

let fuel = 100_000

let store =
  let a = arena ~shared:true in
  let mk = make a in
  let prop = mk (Sort Zero) and u = mk (Sort (Succ Zero)) and x = mk (Bound 0) in
  let app f t = mk (App (f,t)) in
  let id = mk (Lam (u,x)) in
  let rec nest n body = if n = 0 then body else nest (n-1) (app id body) in
  (* Deliberately ill typed, as a later declaration can be after a
     negative inductive occurrence. Only the evaluator sees this. *)
  let self = mk (Lam (u,app x x)) in
  let d name line ty = signature ~name ~line ~params:[] ty in
  Store.of_env (of_list ~last_id:a.next [
    d "finite" 1 (nest (2 * Nbe.block) prop);
    d "cycle" 2 (app self self)])

let decl name = store.decls.(Hashtbl.find store.ids name)

let () =
  let open Nbe in
  let w = create store in
  let begin_ () = start w ~fuel (decl "finite") in
  begin_ ();
  let ty = mk_sort w 0 and other = mk_sort w (lsucc w 0) in
  let a = open_local w ty in
  let b = open_local w other in
  let c = open_local w ty in
  if a = c || type_of w c <> ty || type_of w b <> other then failwith "local identity";
  (match close_local w b with
   | exception Failure _ -> ()
   | () -> failwith "out-of-order close");
  close_local w c;
  close_local w b;
  let abort () =
    if open_local w ty <> c then failwith "unrelated binder changed rank";
    ignore (open_local w other);
    tick w; true in
  if attempt w 0 abort <> -1 then failwith "probe escaped budget";
  if open_local w other <> b || open_local w ty <> c then failwith "probe left locals open";
  close_local w c;
  close_local w b;
  close_local w a;
  let locals = Array.init 20_000 (fun _ -> open_local w ty) in
  Array.iteri (fun i v ->
    if i > 0 && v = locals.(i-1) then failwith "aliased locals") locals;
  begin_ ();
  if open_local w ty <> a then failwith "declaration retained a local";
  reset w;
  begin_ ();
  let t = mk_sort w 0 in
  if vb w (open_local w t) <> 0 then failwith "session retained a local"

let () =
  let open Nbe in
  let w = create store in
  let evaluate name = eval w (decl name).ty 0 0 in
  start w ~fuel (decl "cycle");
  let probe () = ignore (evaluate "cycle"); true in
  if attempt w 10_000 probe <> -1 then failwith "cyclic probe decided conversion";
  if get_sp w <> 0 || Hashtbl.length w.active <> 0 then failwith "probe retained a call";
  (* Many nested identity applications visit the same key successively.
     Only re-entry before its previous evaluation finishes is a cycle. *)
  if evaluate "finite" <> mk_sort w 0 then failwith "finite beta reduction";
  (match evaluate "cycle" with
   | exception Failure msg when msg = "cyclic beta reduction" -> ()
   | _ -> failwith "missing cycle diagnostic");
  reset w;
  start w ~fuel (decl "finite");
  if evaluate "finite" <> mk_sort w 0 then failwith "failed call leaked into next session"
