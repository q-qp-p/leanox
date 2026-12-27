(* An export that keeps annotations (lean4export --export-mdata) gives
   each its own id. Terms drop them, so remember by id which expressions
   are annotations, and what they hide of a constructor's result: the
   arguments under one, counted from the last (Env.Constructor). Most
   exports have none, and then nothing is recorded. *)
type t = { notes : (int,unit) Hashtbl.t; results : (int,int list) Hashtbl.t }

let create () = { notes = Hashtbl.create 1; results = Hashtbl.create 1 }

let note t id = Hashtbl.replace t.notes id ()

let result t id = Option.value ~default:[] (Hashtbl.find_opt t.results id)

let keep t id args = if args <> [] then Hashtbl.replace t.results id args

let[@inline] application t id fn arg =
  if Hashtbl.length t.notes > 0 then
    let outer = List.map succ (result t fn) in
    keep t id (if Hashtbl.mem t.notes arg then 0 :: outer else outer)

(* A function type's result is its body's. *)
let[@inline] forall t id body =
  if Hashtbl.length t.results > 0 then keep t id (result t body)
