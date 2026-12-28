(* The variables, from some number on, that a term under very many
   binders reads. Going out of a binder lowers every number by one, so
   the numbers are kept with one shift for all of them and a run of
   binders shares one list. *)
type t = { shift : int; vars : int list }   (* ascending; variable v - shift *)

let none = { shift = 0; vars = [] }
let is_none r = r.vars = []
let one i = { shift = 0; vars = [i] }
let length r = List.length r.vars

(* What is read outside of a binder, when variables below [near] are
   kept elsewhere: whether one has just become [near - 1], and the rest. *)
let under ~near r = match r.vars with
  | v :: rest when v - r.shift = near ->
      #(true, if rest = [] then none else { shift = r.shift + 1; vars = rest })
  | [] -> #(false, none)
  | _ -> #(false, { r with shift = r.shift + 1 })

(* The numbers of [b] as [a] has them. The tail that is left when one
   list ends is shared. *)
let union a b =
  if is_none a then b else if is_none b then a else begin
    let d = a.shift - b.shift in
    let rec merge xs ys = match xs,ys with
      | [],ys -> if d = 0 then ys else List.map ((+) d) ys
      | xs,[] -> xs
      | x :: xs',y :: ys' ->
          let y' = y + d in
          if x < y' then x :: merge xs' ys
          else if y' < x then y' :: merge xs ys'
          else x :: merge xs' ys' in
    { a with vars = merge a.vars b.vars }
  end

let fold f acc r = List.fold_left (fun acc v -> f acc (v - r.shift)) acc r.vars

(* With a running number beside each variable, from [at] on. *)
let iter_from at f r = List.iteri (fun k v -> f (at + k) (v - r.shift)) r.vars
let for_all_from at f r =
  let rec all at = function
    | [] -> true
    | v :: rest -> f at (v - r.shift) && all (at + 1) rest in
  all at r.vars
